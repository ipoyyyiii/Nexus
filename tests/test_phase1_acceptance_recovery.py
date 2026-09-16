import pytest

from core.phase1_acceptance import evaluate_phase1_acceptance


def _report():
    return {
        "report_quality": {
            "status": "ready",
            "quality_score": 1.0,
            "redaction_leaks": 0,
        }
    }


def _evaluate(tool_runs):
    return evaluate_phase1_acceptance(
        preflight={
            "api_ready": True,
            "worker_ready": True,
            "target_ready": True,
            "provider_ready": True,
        },
        tool_runs=tool_runs,
        reasoning_cycles=[{"cycle_id": "cycle-1", "status": "succeeded"}],
        model_calls=[{"call_id": "call-1", "status": "succeeded"}],
        model_action_traces=[
            {"trace_id": "trace-1", "cycle_id": "cycle-1"}
        ],
        report=_report(),
        dynamic_execution_proven=True,
        recovery_test_passed=True,
    )


def _failed_run(**overrides):
    row = {
        "tool_run_id": "run-failed",
        "session_id": "session-1",
        "tool_name": "httpx_probe",
        "target": "HTTPS://Example.test:443",
        "status": "failed",
        # A direct error mapping is a supported durable shape, not a list of
        # mapping keys that the evaluator might accidentally iterate.
        "errors": {"code": "tool_timeout", "retryable": True},
    }
    row.update(overrides)
    return row


def _recovered_run(**overrides):
    row = {
        "tool_run_id": "run-recovered",
        "session_id": "session-1",
        "tool_name": "httpx_probe",
        # Default HTTP port, root slash, and fragment are presentation-only
        # differences from the failed row's target.
        "target": "https://example.test/##ignored",
        "status": "succeeded",
        "errors": [],
        "metrics": {
            "recovery": {
                "recovered_from_run_id": "run-failed",
                "recovered_from_session_id": "session-1",
                "recovered_from_tool_name": "httpx_probe",
                "recovered_from_target": "https://example.test/",
                "recovery_run_id": "run-recovered",
                "attempt": 2,
            }
        },
    }
    row.update(overrides)
    return row


def _check(result, name):
    return next(item for item in result["checks"] if item["name"] == name)


def test_acceptance_does_not_require_recovery_fixture_without_retryable_failure():
    result = _evaluate([])

    assert result["status"] == "pass"
    recovery_check = _check(result, "retry_recovery_durable")
    assert recovery_check["passed"] is True
    assert recovery_check["actual"]["required"] is False
    assert recovery_check["actual"]["not_applicable"] is True
    assert result["metrics"]["recovery_required"] is False


def test_acceptance_accepts_dict_error_and_explicit_canonical_recovery_lineage():
    result = _evaluate([_failed_run(), _recovered_run()])

    assert result["status"] == "pass"
    assert _check(result, "retry_recovery_durable")["passed"] is True
    assert result["metrics"]["recovered_historical_failures"] == 1
    assert result["metrics"]["unresolved_failure_runs"] == 0
    assert result["metrics"]["failed_runs"] == 0


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("session_id", "session-2", "recovery_session_mismatch"),
        ("tool_name", "different_tool", "recovery_tool_mismatch"),
        ("target", "https://other.example/", "recovery_target_mismatch"),
    ],
)
def test_acceptance_does_not_close_mismatched_recovery_lineage(
    field, value, reason
):
    result = _evaluate([_failed_run(), _recovered_run(**{field: value})])

    assert result["status"] == "fail"
    recovery_check = _check(result, "retry_recovery_durable")
    assert recovery_check["passed"] is False
    assert any(
        item.get("reason") == reason
        for item in recovery_check["actual"]["rejected_links"]
    )
    assert result["metrics"]["recovered_historical_failures"] == 0
    assert result["metrics"]["unresolved_failure_runs"] == 1
    assert result["metrics"]["failed_runs"] == 1


def test_acceptance_does_not_infer_recovery_from_later_success_without_lineage():
    success_without_lineage = _recovered_run()
    success_without_lineage.pop("metrics")

    result = _evaluate([_failed_run(), success_without_lineage])

    assert result["status"] == "fail"
    assert _check(result, "retry_recovery_durable")["passed"] is False
    assert result["metrics"]["recovered_historical_failures"] == 0
    assert result["metrics"]["unresolved_failure_runs"] == 1
    assert result["metrics"]["failed_runs"] == 1
