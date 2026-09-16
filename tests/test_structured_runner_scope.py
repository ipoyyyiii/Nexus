from types import SimpleNamespace

from core.identity_context import ToolExecutionContext, use_execution_context
from core.structured_runner import StructuredToolRunner


class _LabSessionStore:
    """Session store stub: the kernel reads the session rule itself."""

    def __init__(self, scope_rules):
        self.scope_rules = scope_rules

    def validate_active_scope(self, session_id, target=None):
        return True, "Scope accepted."

    def get(self, session_id):
        return {"scope_rules": self.scope_rules}


class _CapturingKernel:
    """Kernel stub: records require kwargs, enforces via the real kernel."""

    def __init__(self, session_store=None):
        self.session_store = session_store
        self.calls = []

    def require(self, *args, **kwargs):
        from core.safety_kernel import SafetyKernel

        kernel = SafetyKernel(session_store=self.session_store)
        self.calls.append(dict(kwargs))
        return kernel.require(*args, **kwargs)

    def __getattr__(self, name):
        if self.session_store is None:
            raise AttributeError(name)
        from core.safety_kernel import SafetyKernel

        return getattr(SafetyKernel(session_store=self.session_store), name)


def _fake_httpx_tool():
    return SimpleNamespace(
        name="httpx_probe",
        invoke=lambda _kwargs: "http://host.docker.internal:8081/login.php [200]",
    )


def _private_lab_results(monkeypatch):
    """Run the kernel DNS check as Docker would resolve the lab host."""
    import socket as _socket

    real_getaddrinfo = _socket.getaddrinfo

    def _lab_getaddrinfo(host, port, *args, **kwargs):
        if str(host).lower().rstrip(".") == "host.docker.internal":
            return [
                (
                    _socket.AF_INET,
                    _socket.SOCK_STREAM,
                    6,
                    "",
                    ("192.168.65.254", int(port or 80)),
                )
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    monkeypatch.setattr(_socket, "getaddrinfo", _lab_getaddrinfo)


def test_nested_authorized_local_lab_dispatch_preserves_private_opt_in(monkeypatch):
    _private_lab_results(monkeypatch)
    store = _LabSessionStore([
        {"pattern": "host.docker.internal", "rule_type": "allow", "allow_private": True}
    ])
    kernel = _CapturingKernel(session_store=store)
    target = "http://host.docker.internal:8081/login.php"
    parent = ToolExecutionContext(
        session_id="session-1",
        job_id="job-1",
        target_origin=target,
        safety_kernel=kernel,
        authorized_lab_mode=True,
        authorized_lab_origin="http://host.docker.internal:8081",
        approval_granted=True,
    )

    with use_execution_context(parent):
        result = StructuredToolRunner(
            session_store=store, safety_kernel=kernel
        ).execute(
            _fake_httpx_tool(),
            {"target": target},
            target=target,
            session_id="session-1",
            job_id="job-1",
        )

    assert result.status == "succeeded"
    # The runner must not pass a caller-side allow_private flag: the kernel
    # derives private access from the session rule itself (anti-SSRF).
    assert all("allow_private" not in call for call in kernel.calls)


def test_authorized_local_lab_dispatch_does_not_expand_to_other_origins(monkeypatch):
    _private_lab_results(monkeypatch)
    store = _LabSessionStore([
        {"pattern": "host.docker.internal", "rule_type": "allow", "allow_private": True}
    ])
    kernel = _CapturingKernel(session_store=store)
    target = "http://host.docker.internal:8081/login.php"
    parent = ToolExecutionContext(
        session_id="session-1",
        job_id="job-1",
        target_origin=target,
        safety_kernel=kernel,
        authorized_lab_mode=True,
        authorized_lab_origin="http://host.docker.internal:8081",
        approval_granted=True,
    )

    with use_execution_context(parent):
        result = StructuredToolRunner(
            session_store=store, safety_kernel=kernel
        ).execute(
            _fake_httpx_tool(),
            {"target": "http://host.docker.internal:3001/"},
            target="http://host.docker.internal:3001/",
            session_id="session-1",
            job_id="job-1",
        )

    assert result.status == "succeeded"
    assert all("allow_private" not in call for call in kernel.calls)


def test_private_lab_rejected_without_explicit_session_rule(monkeypatch):
    _private_lab_results(monkeypatch)
    store = _LabSessionStore([
        {"pattern": "host.docker.internal", "rule_type": "allow"}
    ])
    kernel = _CapturingKernel(session_store=store)
    target = "http://host.docker.internal:8081/login.php"
    parent = ToolExecutionContext(
        session_id="session-1",
        job_id="job-1",
        target_origin=target,
        safety_kernel=kernel,
        authorized_lab_mode=True,
        authorized_lab_origin="http://host.docker.internal:8081",
        approval_granted=True,
    )

    with use_execution_context(parent):
        result = StructuredToolRunner(
            session_store=store, safety_kernel=kernel
        ).execute(
            _fake_httpx_tool(),
            {"target": target},
            target=target,
            session_id="session-1",
            job_id="job-1",
        )

    # Preapproval context must never widen kernel egress: without the
    # explicit session rule the private lab target stays rejected.
    assert result.status == "failed"
    assert any(
        str(getattr(error, "code", "")) in {"scope_rejected", "private_ip_rejected"}
        for error in (result.errors or [])
    )
