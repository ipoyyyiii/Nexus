import json

from core.adaptive_planner import CAPABILITIES, AdaptiveHypothesisPlanner
from core.structured_contract import result_from_legacy
from core.tool_registry import get_tool_registry


def test_planner_capabilities_expose_only_public_registry_tool_names():
    public_names = {item.public_name for item in get_tool_registry()}
    planner_names = {
        tool_name
        for capability in CAPABILITIES.values()
        for tool_name in capability.tools
        if tool_name != "__recon_mission__"
    }

    assert planner_names <= public_names
    assert CAPABILITIES["sql_injection"].tools[0] == "SQL Injection Scanner"
    assert CAPABILITIES["xss"].tools[0] == "XSS & CSRF Detector"
    assert CAPABILITIES["path_traversal"].tools[0] == "LFI/RFI Scanner"


def test_legacy_planner_alias_is_canonicalized_before_validation():
    traces = AdaptiveHypothesisPlanner.validate_model_actions(
        "cycle-1",
        [{
            "action_type": "run_read_only",
            "tool_name": "scan_sql_injection",
            "endpoint_ref": "http://fixture.local/search",
            "hypothesis_id": "h-1",
        }],
        known_targets={"http://fixture.local/search"},
        known_evidence=set(),
        known_tools={"SQL Injection Scanner"},
    )

    assert traces[0].valid is True
    assert traces[0].action.tool_name == "SQL Injection Scanner"


def test_failed_tool_counts_share_the_public_registry_key():
    counts = AdaptiveHypothesisPlanner._failed_tool_counts([
        {"tool_name": "scan_sql_injection", "status": "failed"},
        {"tool_name": "SQL Injection Scanner", "status": "cancelled"},
    ])

    assert counts == {"SQL Injection Scanner": 2}


def test_common_legacy_failure_prefixes_become_authoritative_failures():
    samples = (
        "Recon failed total men. Error: network timeout",
        "SQLi scan error: [Errno 101] Network is unreachable",
        "Request failed: connection refused",
    )

    for sample in samples:
        result = result_from_legacy("legacy_tool", "http://fixture.local", sample)
        assert result.status == "failed"
        assert result.observations == []
        assert len(result.errors) == 1
        assert result.errors[0].code in {
            "legacy_tool_timeout",
            "legacy_tool_transport_error",
        }


def test_ordinary_legacy_observation_is_not_misclassified_as_failure():
    result = result_from_legacy(
        "legacy_tool",
        "http://fixture.local",
        json.dumps({
            "summary": "The scan completed successfully.",
            "message": "No vulnerabilities found; error budget remains unused.",
        }),
    )

    assert result.status == "succeeded"
    assert result.errors == []
    assert len(result.observations) == 1


def test_explicit_no_error_observation_is_not_misclassified_as_failure():
    result = result_from_legacy(
        "legacy_tool",
        "http://fixture.local",
        "No error: target responded normally.",
    )

    assert result.status == "succeeded"
    assert result.errors == []
    assert len(result.observations) == 1
