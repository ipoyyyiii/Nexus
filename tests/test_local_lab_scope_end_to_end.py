"""Live-like local-lab scope proof without a live provider or target.

Spins an ephemeral HTTP fixture on 127.0.0.1, then runs a REAL
``StructuredToolRunner.execute`` (not a pure helper) through the REAL
``SafetyKernel``:

- with an explicit ``allow_private:true`` session rule the lab dispatch
  succeeds and the recon mission reports ``local_lab_bounds_applied=true``;
- without the rule the same dispatch fails closed with a typed
  scope/private rejection and the mission reports bounds not applied.

This is the regression gate for EVENT-029: preapproval/kernel/recon must
never disagree again.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace
from urllib.parse import urlsplit

from core.authorized_lab_mode import (
    is_authorized_lab_target,
    is_local_lab_scope,
    issue_preapproval,
)
from core.identity_context import ToolExecutionContext, use_execution_context
from core.recon_orchestrator import ReconOrchestrator
from core.safety_kernel import SafetyKernel
from core.structured_runner import StructuredToolRunner


LAB_CONFIG = {
    "authorized_local_lab_mode": {
        "enabled": True,
        "allowed_origins": [],
        "allowed_risks": ["low", "medium"],
    }
}


class _FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"status": "ok", "path": self.path}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def _start_fixture():
    server = HTTPServer(("127.0.0.1", 0), _FixtureHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


class _LabSessionStore:
    def __init__(self, scope_rules):
        self._rules = scope_rules

    def validate_active_scope(self, session_id, target=None):
        from core.session_store import validate_session_scope
        from urllib.parse import urlparse

        domain = urlparse(target).hostname if target else "127.0.0.1"
        return validate_session_scope(domain or "", self._rules)

    def get(self, session_id):
        return {
            "scope_rules": self._rules,
            "authorization_confirmed": True,
        }


def _lab_tool():
    from core.tool_transport import guarded_requests

    def _invoke(kwargs):
        url = kwargs.get("target") or kwargs.get("url") or ""
        response = guarded_requests.get(url, timeout=10)
        return json.dumps({"status": "ok", "http_status": response.status_code})

    return SimpleNamespace(name="httpx_probe", invoke=_invoke)


def _context(session_id, job_id, target, store):
    kernel = SafetyKernel(session_store=store)
    return ToolExecutionContext(
        session_id=session_id,
        job_id=job_id,
        target_origin=target,
        safety_kernel=kernel,
        approval_granted=True,
    ), kernel


def test_lab_scope_helpers_agree_on_explicit_private_rule():
    rules = [{"pattern": "127.0.0.1", "rule_type": "allow", "allow_private": True}]
    context = {"authorization_confirmed": True, "scope_rules": rules}
    in_scope, _, _ = is_local_lab_scope(
        target="http://127.0.0.1:8080/", session_context=context
    )
    assert in_scope is True
    authorized, _, _ = is_authorized_lab_target(
        target="http://127.0.0.1:8080/",
        session_context=context,
        config=LAB_CONFIG,
    )
    # The test config allowlists no origins, so approval power stays off
    # while the conservative mission scope is on.
    assert authorized is False

    bare = {"authorization_confirmed": True, "scope_rules": []}
    in_scope_bare, _, _ = is_local_lab_scope(
        target="http://127.0.0.1:8080/", session_context=bare
    )
    assert in_scope_bare is False


def test_issue_preapproval_requires_explicit_session_rule():
    approved = issue_preapproval(
        session_id="session-1",
        target="http://127.0.0.1:8080/",
        session_context={
            "authorization_confirmed": True,
            "scope_rules": [
                {"pattern": "127.0.0.1", "rule_type": "allow", "allow_private": True}
            ],
        },
        scan_config={"authorized_local_lab_mode": True},
        config={
            "authorized_local_lab_mode": {
                "enabled": True,
                "allowed_origins": ["http://127.0.0.1:8080"],
                "allowed_risks": ["low", "medium"],
            }
        },
    )
    assert approved.approved is True

    denied = issue_preapproval(
        session_id="session-1",
        target="http://127.0.0.1:8080/",
        session_context={
            "authorization_confirmed": True,
            "scope_rules": [{"pattern": "127.0.0.1", "rule_type": "allow"}],
        },
        scan_config={"authorized_local_lab_mode": True},
        config={
            "authorized_local_lab_mode": {
                "enabled": True,
                "allowed_origins": ["http://127.0.0.1:8080"],
                "allowed_risks": ["low", "medium"],
            }
        },
    )
    assert denied.approved is False
    assert "allow_private" in denied.reason


def test_real_runner_reaches_lab_with_explicit_rule():
    server = _start_fixture()
    try:
        port = server.server_address[1]
        target = f"http://127.0.0.1:{port}/benchmark/"
        rules = [{"pattern": "127.0.0.1", "rule_type": "allow", "allow_private": True}]
        store = _LabSessionStore(rules)
        context, kernel = _context("session-lab", "job-lab", target, store)
        runner = StructuredToolRunner(session_store=store, safety_kernel=kernel)
        with use_execution_context(context):
            result = runner.execute(
                _lab_tool(),
                {"target": target},
                target=target,
                session_id="session-lab",
                job_id="job-lab",
            )
        assert result.status == "succeeded"
        assert "200" in (result.summary or "")

        mission = ReconOrchestrator(session_store=store)
        _, applied = mission._bounded_mission_config(
            target, "session-lab", {"local_lab_bounds": {}}
        )
        assert applied is True
    finally:
        server.shutdown()


def test_real_runner_rejects_lab_without_explicit_rule():
    server = _start_fixture()
    try:
        port = server.server_address[1]
        target = f"http://127.0.0.1:{port}/benchmark/"
        store = _LabSessionStore(
            [{"pattern": "127.0.0.1", "rule_type": "allow"}]
        )
        context, kernel = _context("session-lab", "job-lab", target, store)
        runner = StructuredToolRunner(session_store=store, safety_kernel=kernel)
        with use_execution_context(context):
            result = runner.execute(
                _lab_tool(),
                {"target": target},
                target=target,
                session_id="session-lab",
                job_id="job-lab",
            )
        assert result.status == "failed"
        codes = {
            str(getattr(error, "code", ""))
            for error in (result.errors or [])
        }
        assert codes & {"scope_rejected", "private_ip_rejected"}

        mission = ReconOrchestrator(session_store=store)
        _, applied = mission._bounded_mission_config(
            target, "session-lab", {"local_lab_bounds": {}}
        )
        assert applied is False
    finally:
        server.shutdown()


def test_recon_plan_skips_perimeter_for_scoped_lab():
    store = _LabSessionStore(
        [{"pattern": "127.0.0.1", "rule_type": "allow", "allow_private": True}]
    )
    mission = ReconOrchestrator(
        session_store=store, registry_lookup=lambda name: object()
    )
    plan = mission.plan("http://127.0.0.1:8080/", "session-lab")
    by_name = {item["public_name"]: item for item in plan}
    assert by_name["httpx_probe"]["status"] == "eligible"
    assert urlsplit("http://127.0.0.1:8080/").hostname == "127.0.0.1"
