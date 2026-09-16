from types import SimpleNamespace
from unittest.mock import patch

import requests

from core.execution_contract import ResourceBudgetV1
from core.identity_context import ToolExecutionContext, use_execution_context
from core.safety_kernel import GuardedHttpClient, SafetyKernel, _allow_insecure_tls_for_url


class _LocalScope:
    def get(self, _session_id):
        return {
            "scope_rules": [{
                "pattern": "127.0.0.1",
                "rule_type": "allow",
                "allow_private": True,
            }]
        }

    def validate_active_scope(self, _session_id, _target):
        return True, "authorized local fixture"


def _context(*, authorized: bool, origin: str):
    return ToolExecutionContext(
        session_id="session",
        job_id="job",
        tool_run_id="run",
        target_origin=origin,
        authorized_lab_mode=authorized,
        authorized_lab_origin=origin,
        safety_kernel=SafetyKernel(session_store=_LocalScope()),
        budget=ResourceBudgetV1(max_requests=20),
        approval_granted=True,
    )


def test_verify_false_is_allowed_for_exact_authorized_lab_origin(monkeypatch):
    monkeypatch.setattr(
        "core.config_loader.get_setting",
        lambda name, default=None: True if name == "safety.tls_verify" else default,
    )
    context = _context(authorized=True, origin="https://127.0.0.1:8443")
    response = requests.Response()
    response.status_code = 200
    response.url = "https://127.0.0.1:8443/benchmark/"
    response._content = b"ok"
    response.headers = {}

    client = GuardedHttpClient(
        context.safety_kernel,
        "session",
        job_id="job",
        tool_run_id="run",
        budget=context.budget,
    )
    with use_execution_context(context), patch.object(
        client._session, "request", return_value=response
    ) as request:
        client.get("https://127.0.0.1:8443/benchmark/", verify=False)

    assert request.call_args.kwargs["verify"] is False


def test_verify_false_stays_strict_outside_exact_authorized_origin(monkeypatch):
    monkeypatch.setattr(
        "core.config_loader.get_setting",
        lambda name, default=None: True if name == "safety.tls_verify" else default,
    )
    context = _context(authorized=True, origin="https://127.0.0.1:8443")
    with use_execution_context(context):
        assert _allow_insecure_tls_for_url("https://127.0.0.1:8444/benchmark/") is False
        assert _allow_insecure_tls_for_url("https://example.test/") is False

    unapproved = _context(authorized=False, origin="https://127.0.0.1:8443")
    with use_execution_context(unapproved):
        assert _allow_insecure_tls_for_url("https://127.0.0.1:8443/benchmark/") is False
