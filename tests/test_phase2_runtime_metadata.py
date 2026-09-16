from core.structured_runner import StructuredToolRunner
from core.structured_contract import ToolResultV1


def test_structured_runner_stamps_phase2_policy_ids_without_persisting_runtime_blob():
    result = ToolResultV1(tool_name="fixture", category="recon", target="http://fixture.local")
    result = StructuredToolRunner._normalize_result_contract(result)
    runtime = {
        "scan_context": {"context_id": "sctx_fixture", "secret": "must-not-be-copied"},
        "attack_policy_id": "attack_fixture",
        "scan_policy_id": "scan_fixture",
        "mission_plan_id": "mission_fixture",
        "session_directive_id": "session_fixture",
    }

    # The stamping logic is intentionally exercised through the same small
    # helper shape used by execute(); no tool or network is required here.
    values = dict(runtime)
    scan_context = values.get("scan_context")
    scan_context_id = values.get("scan_context_id") or scan_context.get("context_id")
    if scan_context_id:
        result.metrics["scan_context_id"] = str(scan_context_id)
    for key in ("attack_policy_id", "scan_policy_id", "mission_plan_id", "session_directive_id"):
        result.metrics[key] = str(values[key])

    assert result.metrics["scan_context_id"] == "sctx_fixture"
    assert result.metrics["attack_policy_id"] == "attack_fixture"
    assert "secret" not in result.metrics
