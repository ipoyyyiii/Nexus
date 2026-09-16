import pytest

from core.execution_outcome import (
    AcceptanceStatus,
    JobStatus,
    PhaseStatus,
    ToolOutcome,
    ToolStatus,
    reduce_execution_outcome,
)


def test_optional_tool_failure_keeps_job_inspectable_but_requires_review():
    result = reduce_execution_outcome(
        [
            ToolOutcome(
                "httpx_probe",
                ToolStatus.SUCCEEDED,
                capability="surface_probe",
            ),
            ToolOutcome(
                "browser_extract_surface",
                ToolStatus.FAILED,
                capability="browser_surface",
                error_code="browser_timeout",
            ),
        ],
        required_capabilities=["surface_probe"],
    )

    assert result.tool_status is ToolStatus.FAILED
    assert result.phase_status is PhaseStatus.PARTIAL
    assert result.job_status is JobStatus.COMPLETED_WITH_GAPS
    assert result.acceptance_status is AcceptanceStatus.REVIEW_REQUIRED
    assert result.failed_tools == ("browser_extract_surface",)
    assert result.missing_required_capabilities == ()
    assert result.reasons == ("tool_execution_gap",)


def test_required_capability_missing_fails_acceptance_without_hiding_job_data():
    result = reduce_execution_outcome(
        [
            ToolOutcome(
                "browser_extract_surface",
                "failed",
                capability="browser_surface",
            )
        ],
        required_capabilities=["browser_surface", "auth_surface"],
    )

    assert result.tool_status is ToolStatus.FAILED
    assert result.phase_status is PhaseStatus.PARTIAL
    assert result.job_status is JobStatus.COMPLETED_WITH_GAPS
    assert result.acceptance_status is AcceptanceStatus.FAILED
    assert result.missing_required_capabilities == (
        "auth_surface",
        "browser_surface",
    )
    assert result.incomplete_tools == ("browser_extract_surface",)
    assert result.reasons == ("required_capability_missing", "tool_execution_gap")


def test_integrity_failure_is_hard_failure_even_when_tools_succeeded():
    result = reduce_execution_outcome(
        [ToolOutcome("httpx_probe", "succeeded", capability="surface_probe")],
        required_capabilities=["surface_probe"],
        integrity_failure=True,
    )

    assert result.tool_status is ToolStatus.SUCCEEDED
    assert result.phase_status is PhaseStatus.FAILED
    assert result.job_status is JobStatus.FAILED
    assert result.acceptance_status is AcceptanceStatus.FAILED
    assert result.reasons == ("integrity_failure",)


def test_provider_contract_failure_is_hard_failure_and_preserves_tool_status():
    result = reduce_execution_outcome(
        [ToolOutcome("httpx_probe", "failed", capability="surface_probe")],
        provider_contract_failure=True,
    )

    assert result.tool_status is ToolStatus.FAILED
    assert result.phase_status is PhaseStatus.FAILED
    assert result.job_status is JobStatus.FAILED
    assert result.acceptance_status is AcceptanceStatus.FAILED
    assert result.reasons == ("provider_contract_failure", "tool_execution_gap")


def test_all_mandatory_capabilities_passing_produces_completed_and_accepted():
    result = reduce_execution_outcome(
        [
            ToolOutcome("httpx_probe", "succeeded", capability="surface_probe"),
            ToolOutcome("api_inventory", "succeeded", capability="api_surface"),
        ],
        required_capabilities=["surface_probe", "api_surface"],
    )

    assert result.tool_status is ToolStatus.SUCCEEDED
    assert result.phase_status is PhaseStatus.PASSED
    assert result.job_status is JobStatus.COMPLETED
    assert result.acceptance_status is AcceptanceStatus.PASSED
    assert result.failed_tools == ()
    assert result.incomplete_tools == ()
    assert result.missing_required_capabilities == ()
    assert result.reasons == ()


def test_successful_alternate_coverage_is_not_marked_missing_but_failed_tool_remains_visible():
    result = reduce_execution_outcome(
        [
            ToolOutcome(
                "browser_extract_surface",
                "failed",
                capability="browser_surface",
            ),
            ToolOutcome(
                "http_surface_crawler",
                "succeeded",
                capability="browser_surface",
            ),
        ],
        required_capabilities=["browser_surface"],
    )

    assert result.missing_required_capabilities == ()
    assert result.phase_status is PhaseStatus.PARTIAL
    assert result.job_status is JobStatus.COMPLETED_WITH_GAPS
    assert result.acceptance_status is AcceptanceStatus.REVIEW_REQUIRED
    assert result.failed_tools == ("browser_extract_surface",)


def test_partial_and_skipped_tools_are_gaps_not_successes():
    result = reduce_execution_outcome(
        [
            ToolOutcome("browser", "partial"),
            ToolOutcome("dns", "skipped"),
        ]
    )

    assert result.tool_status is ToolStatus.PARTIAL
    assert result.phase_status is PhaseStatus.PARTIAL
    assert result.job_status is JobStatus.COMPLETED_WITH_GAPS
    assert result.acceptance_status is AcceptanceStatus.REVIEW_REQUIRED
    assert result.incomplete_tools == ("browser", "dns")


def test_input_validation_rejects_unknown_status_and_empty_tool_name():
    with pytest.raises(ValueError, match="tool_name"):
        ToolOutcome("", "succeeded")

    with pytest.raises(ValueError, match="unknown tool status"):
        ToolOutcome("probe", "unknown")


def test_explicit_durable_coverage_can_satisfy_a_required_capability():
    result = reduce_execution_outcome(
        [],
        required_capabilities="api_surface",
        covered_capabilities=["api_surface"],
    )

    assert result.tool_status is ToolStatus.SUCCEEDED
    assert result.phase_status is PhaseStatus.PASSED
    assert result.job_status is JobStatus.COMPLETED
    assert result.acceptance_status is AcceptanceStatus.PASSED
