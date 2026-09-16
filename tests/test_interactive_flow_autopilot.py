import json
import sys
from types import SimpleNamespace

import core.interactive_flow as flow


class _PhaseCancellation:
    def is_cancelled(self, _job_id):
        return False


class _PhaseContinue:
    def request_continue(self, _job_id):
        return True


class _PhaseWorkflow:
    def __init__(self):
        self.events = []

    def record_event(self, event_type, **payload):
        self.events.append((event_type, payload))


class _PhaseState:
    def __init__(self):
        self.workflow = _PhaseWorkflow()

    def update_from_recon(self, _result):
        return None

    def update_from_vuln(self, _result):
        return None


class _PhaseSessionStore:
    def __init__(self):
        self.saved = []

    def save_state(self, session_id, state, phase=None):
        self.saved.append((session_id, state, phase))


def test_autopilot_skips_interactive_phase_and_proceeds_to_assessor(monkeypatch):
    updates = []
    saved = []

    monkeypatch.setattr(
        flow,
        "get_execution_context",
        lambda: SimpleNamespace(auto_pilot=True),
        raising=False,
    )

    class _Cancellation:
        def is_cancelled(self, _job_id):
            return False

    def save_message(*args):
        saved.append(args)

    result = flow.run_phase2_interactive(
        "job-1",
        "session-1",
        "http://fixture.local",
        True,
        _Cancellation(),
        object(),
        lambda job_id, **kwargs: updates.append((job_id, kwargs)),
        save_message,
        {},
    )

    assert result is True
    assert saved == []
    assert updates == [
        (
            "job-1",
            {
                "status": "running",
                "message": "Phase 2 skipped. Auto-Pilot: proceeding to final assessment.",
            },
        )
    ]


def test_run_phase1_returns_failed_for_phase_exception_not_cancelled(monkeypatch):
    state = _PhaseState()
    session_store = _PhaseSessionStore()
    updates = []
    all_results = {}

    monkeypatch.setattr(
        "core.target_state.get_target_state",
        lambda: state,
    )
    monkeypatch.setattr(
        "core.config_loader.get_setting",
        lambda key, default=None: (
            {"enabled": True}
            if key == "autonomous_web_pentest"
            else default
        ),
    )
    monkeypatch.setattr(
        flow,
        "_run_approved_recon_action",
        lambda **_kwargs: json.dumps({
            "status": "failed",
            "error": "provider contract failed",
        }),
    )
    monkeypatch.setitem(sys.modules, "api", SimpleNamespace(session_store=session_store))

    result = flow.run_phase1(
        job_id="job-failed",
        session_id="session-failed",
        target="http://fixture.local",
        goal="audit",
        memory_context="",
        llm_recon=None,
        llm_analis=None,
        all_results=all_results,
        all_reports=[],
        auto_pilot=True,
        cancellation_store=_PhaseCancellation(),
        continue_store=_PhaseContinue(),
        update_job=lambda job_id, **kwargs: updates.append((job_id, kwargs)),
        save_message=lambda *_args: None,
        scan_preset="recon-only",
    )

    assert result == "failed"
    assert all_results["recon"].startswith("Error:")
    assert state.workflow.events[0][0] == "phase_failed"
    assert session_store.saved[-1][2] == "FAILED"
    assert any("Error in phase recon" in row[1]["message"] for row in updates)


def test_run_phase1_returns_cancelled_only_for_cancellation(monkeypatch):
    class _Cancelled:
        def is_cancelled(self, _job_id):
            return True

    monkeypatch.setattr(
        "core.target_state.get_target_state",
        _PhaseState,
    )
    monkeypatch.setattr(
        "core.config_loader.get_setting",
        lambda _key, default=None: default,
    )

    assert flow.run_phase1(
        job_id="job-cancelled",
        session_id="session-cancelled",
        target="http://fixture.local",
        goal="audit",
        memory_context="",
        llm_recon=None,
        llm_analis=None,
        all_results={},
        all_reports=[],
        auto_pilot=True,
        cancellation_store=_Cancelled(),
        continue_store=_PhaseContinue(),
        update_job=lambda *_args, **_kwargs: None,
        save_message=lambda *_args: None,
        scan_preset="recon-only",
    ) == "cancelled"


def test_run_phase1_preserves_usable_partial_phase_for_scoped_reduction(monkeypatch):
    state = _PhaseState()
    session_store = _PhaseSessionStore()
    updates = []
    all_results = {}
    partial_result = json.dumps({
        "status": "partial",
        "execution": {"status": "partial"},
        "actions": [{"tool": "httpx_probe", "status": "succeeded"}],
        "stop_reason": "one optional browser capability timed out",
    })

    monkeypatch.setattr(
        "core.target_state.get_target_state",
        lambda: state,
    )
    monkeypatch.setattr(
        "core.config_loader.get_setting",
        lambda key, default=None: (
            {"enabled": True}
            if key == "autonomous_web_pentest"
            else default
        ),
    )
    monkeypatch.setattr(
        flow,
        "_run_approved_recon_action",
        lambda **_kwargs: partial_result,
    )
    monkeypatch.setitem(
        sys.modules,
        "api",
        SimpleNamespace(session_store=session_store),
    )

    result = flow.run_phase1(
        job_id="job-partial",
        session_id="session-partial",
        target="http://fixture.local",
        goal="audit",
        memory_context="",
        llm_recon=None,
        llm_analis=None,
        all_results=all_results,
        all_reports=[],
        auto_pilot=True,
        cancellation_store=_PhaseCancellation(),
        continue_store=_PhaseContinue(),
        update_job=lambda job_id, **kwargs: updates.append((job_id, kwargs)),
        save_message=lambda *_args: None,
        scan_preset="recon-only",
    )

    assert result == "partial"
    assert all_results["recon"] == partial_result
    assert [event[0] for event in state.workflow.events] == [
        "phase_result",
        "phase_partial",
    ]
    assert not any(event[0] == "phase_failed" for event in state.workflow.events)
    assert not any("Error in phase recon" in row[1].get("message", "") for row in updates)


def test_strict_recon_uses_ai_lane_selection_with_bounded_followups(monkeypatch):
    calls = []

    monkeypatch.setattr(
        "core.config_loader.get_config",
        lambda: {"reasoning_mode": "strict", "reasoning": {"fallback_model_ids": []}},
    )

    class FakeGateway:
        def __init__(self, **kwargs):
            calls.append(("gateway_init", kwargs))

        def reason(self, **kwargs):
            calls.append(("reason", kwargs))
            return {
                "status": "succeeded",
                "cycle_id": "ai-recon-cycle",
                "model_id": "local-recon-model",
                "provider": "local",
                "hypotheses": [],
                "actions": [{
                    "action_type": "observe",
                    "tool_name": "browser_extract_surface",
                    "endpoint_ref": "http://fixture.local",
                    "side_effect_class": "read",
                    "rationale": "Inspect the browser surface discovered at the target.",
                }],
                "stop": {"triggered": False, "kind": "operator"},
            }

    class FakeMission:
        def __init__(self, **kwargs):
            pass

        def plan(self, target, session_id, **kwargs):
            return [
                {
                    "public_name": "browser_extract_surface",
                    "lane": "browser",
                    "risk": "read_only",
                    "raw_network": False,
                    "approval_required": False,
                    "status": "eligible",
                },
                {
                    "public_name": "Active Recon Target",
                    "lane": "perimeter",
                    "risk": "high",
                    "raw_network": True,
                    "approval_required": True,
                    "status": "skipped",
                    "reason": "raw_network_disabled",
                },
            ]

        def execute(self, target, session_id, **kwargs):
            calls.append(("mission", target, session_id, kwargs))
            return {"status": "succeeded", "plan": [], "counts": {}, "execution": {}}

    monkeypatch.setattr("core.reasoning_gateway.ReasoningGateway", FakeGateway)
    monkeypatch.setattr("core.recon_orchestrator.ReconOrchestrator", FakeMission)
    monkeypatch.setattr("api.session_store", object(), raising=False)
    monkeypatch.setattr("api.structured_repository", object(), raising=False)

    result = flow._run_approved_recon_action(
        action_tools=["__recon_mission__"],
        target="http://fixture.local",
        goal="map the browser surface",
        session_id="session-recon",
        job_id="job-recon",
        reasoning_model_id="local-recon-model",
    )
    payload = json.loads(result)

    assert payload["reasoning"]["planner_source"] == "model"
    assert payload["reasoning"]["selected_tools"] == ["browser_extract_surface"]
    reason_call = next(item for item in calls if item[0] == "reason")
    advertised = {
        item["tool_name"]
        for item in reason_call[1]["available_capabilities"]
    }
    assert advertised == {"browser_extract_surface"}
    mission_call = next(item for item in calls if item[0] == "mission")
    assert mission_call[3]["selected_tools"] == ["browser_extract_surface"]
    assert mission_call[3]["adaptive_selection"] is True
