"""Pure reduction of execution results into phase, job, and acceptance status.

This module intentionally has no application, persistence, network, or schema
dependencies. It is a small decision boundary that keeps four concerns
separate:

* tool_status describes the aggregate state of tool executions;
* phase_status describes whether the phase is complete, partial, or hard
  failed;
* job_status describes whether the job completed normally or with gaps;
* acceptance_status describes whether the result may be accepted.

The reducer is deliberately conservative about mandatory coverage while being
resilient to non-mandatory tool failures. A partial job is not a successful
acceptance, but it remains inspectable instead of being converted into a
generic application error.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Optional


class ToolStatus(str, Enum):
    """Status of an individual tool execution or its aggregate."""

    SUCCEEDED = "succeeded"
    FAILED = "failed"
    PARTIAL = "partial"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class PhaseStatus(str, Enum):
    """Status of a phase after reducing its tool outcomes."""

    PASSED = "passed"
    PARTIAL = "partial"
    FAILED = "failed"
    BLOCKED = "blocked"


class JobStatus(str, Enum):
    """Status of the containing job."""

    COMPLETED = "completed"
    COMPLETED_WITH_GAPS = "completed_with_gaps"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AcceptanceStatus(str, Enum):
    """Independent acceptance decision for the reduced execution result."""

    PASSED = "passed"
    REVIEW_REQUIRED = "review_required"
    FAILED = "failed"


_NON_SUCCESS_TOOL_STATUSES = frozenset(
    {
        ToolStatus.FAILED,
        ToolStatus.PARTIAL,
        ToolStatus.SKIPPED,
        ToolStatus.CANCELLED,
    }
)


def _normalise_status(value: ToolStatus | str) -> ToolStatus:
    if isinstance(value, ToolStatus):
        return value
    try:
        return ToolStatus(str(value).strip().lower())
    except ValueError as exc:
        raise ValueError(f"unknown tool status: {value!r}") from exc


def _normalise_labels(
    values: Optional[Iterable[str]],
    *,
    field_name: str,
) -> frozenset[str]:
    if values is None:
        return frozenset()
    if isinstance(values, str):
        values = (values,)

    labels: set[str] = set()
    for value in values:
        if not isinstance(value, str):
            raise TypeError(f"{field_name} must contain strings")
        label = value.strip()
        if not label:
            raise ValueError(f"{field_name} cannot contain empty labels")
        labels.add(label)
    return frozenset(labels)


@dataclass(frozen=True)
class ToolOutcome:
    """Immutable, application-independent result for one tool run."""

    tool_name: str
    status: ToolStatus | str
    capability: str = ""
    error_code: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.tool_name, str):
            raise TypeError("tool_name must be a string")
        if not isinstance(self.capability, str):
            raise TypeError("capability must be a string")
        if not isinstance(self.error_code, str):
            raise TypeError("error_code must be a string")
        if not isinstance(self.status, (ToolStatus, str)):
            raise TypeError("status must be a ToolStatus or string")

        tool_name = self.tool_name.strip()
        if not tool_name:
            raise ValueError("tool_name cannot be empty")

        object.__setattr__(self, "tool_name", tool_name)
        object.__setattr__(self, "status", _normalise_status(self.status))
        object.__setattr__(self, "capability", self.capability.strip())
        object.__setattr__(self, "error_code", self.error_code.strip())


@dataclass(frozen=True)
class ExecutionOutcome:
    """The four independent status layers and the facts behind them."""

    tool_status: ToolStatus
    phase_status: PhaseStatus
    job_status: JobStatus
    acceptance_status: AcceptanceStatus
    tool_outcomes: tuple[ToolOutcome, ...]
    failed_tools: tuple[str, ...]
    incomplete_tools: tuple[str, ...]
    missing_required_capabilities: tuple[str, ...]
    reasons: tuple[str, ...]


def _aggregate_tool_status(outcomes: tuple[ToolOutcome, ...]) -> ToolStatus:
    """Reduce individual tool states without changing higher-level state."""

    if not outcomes:
        return ToolStatus.SUCCEEDED
    if any(outcome.status is ToolStatus.FAILED for outcome in outcomes):
        return ToolStatus.FAILED
    if any(outcome.status is ToolStatus.CANCELLED for outcome in outcomes):
        return ToolStatus.CANCELLED
    if any(
        outcome.status in {ToolStatus.PARTIAL, ToolStatus.SKIPPED}
        for outcome in outcomes
    ):
        return ToolStatus.PARTIAL
    return ToolStatus.SUCCEEDED


def reduce_execution_outcome(
    tool_outcomes: Iterable[ToolOutcome],
    *,
    required_capabilities: Optional[Iterable[str]] = None,
    covered_capabilities: Optional[Iterable[str]] = None,
    integrity_failure: bool = False,
    provider_contract_failure: bool = False,
) -> ExecutionOutcome:
    """Purely reduce tool results into independent execution statuses.

    covered_capabilities may contain durable coverage produced outside the
    supplied tool list. Successful tools also contribute their non-empty
    capability automatically. Partial, failed, skipped, and cancelled tools
    never claim complete capability coverage.

    Reduction precedence is:

    1. integrity/provider-contract failure -> hard failure;
    2. missing required capability -> completed with gaps, failed acceptance;
    3. non-mandatory tool gap -> completed with gaps, review required;
    4. all mandatory work passed -> completed, passed acceptance.

    The function never performs I/O, retries, persistence, or network access.
    """

    outcomes = tuple(tool_outcomes)
    for outcome in outcomes:
        if not isinstance(outcome, ToolOutcome):
            raise TypeError("tool_outcomes must contain ToolOutcome values")

    required = _normalise_labels(
        required_capabilities,
        field_name="required_capabilities",
    )
    covered = set(
        _normalise_labels(
            covered_capabilities,
            field_name="covered_capabilities",
        )
    )
    covered.update(
        outcome.capability
        for outcome in outcomes
        if outcome.status is ToolStatus.SUCCEEDED and outcome.capability
    )

    tool_status = _aggregate_tool_status(outcomes)
    failed_tools = tuple(
        outcome.tool_name
        for outcome in outcomes
        if outcome.status is ToolStatus.FAILED
    )
    incomplete_tools = tuple(
        outcome.tool_name
        for outcome in outcomes
        if outcome.status in _NON_SUCCESS_TOOL_STATUSES
    )
    missing = tuple(sorted(required - covered))

    reasons: list[str] = []
    if integrity_failure:
        reasons.append("integrity_failure")
    if provider_contract_failure:
        reasons.append("provider_contract_failure")
    if missing:
        reasons.append("required_capability_missing")
    if incomplete_tools:
        reasons.append("tool_execution_gap")

    if integrity_failure or provider_contract_failure:
        return ExecutionOutcome(
            tool_status=tool_status,
            phase_status=PhaseStatus.FAILED,
            job_status=JobStatus.FAILED,
            acceptance_status=AcceptanceStatus.FAILED,
            tool_outcomes=outcomes,
            failed_tools=failed_tools,
            incomplete_tools=incomplete_tools,
            missing_required_capabilities=missing,
            reasons=tuple(reasons),
        )

    if missing:
        return ExecutionOutcome(
            tool_status=tool_status,
            phase_status=PhaseStatus.PARTIAL,
            job_status=JobStatus.COMPLETED_WITH_GAPS,
            acceptance_status=AcceptanceStatus.FAILED,
            tool_outcomes=outcomes,
            failed_tools=failed_tools,
            incomplete_tools=incomplete_tools,
            missing_required_capabilities=missing,
            reasons=tuple(reasons),
        )

    if incomplete_tools:
        return ExecutionOutcome(
            tool_status=tool_status,
            phase_status=PhaseStatus.PARTIAL,
            job_status=JobStatus.COMPLETED_WITH_GAPS,
            acceptance_status=AcceptanceStatus.REVIEW_REQUIRED,
            tool_outcomes=outcomes,
            failed_tools=failed_tools,
            incomplete_tools=incomplete_tools,
            missing_required_capabilities=missing,
            reasons=tuple(reasons),
        )

    return ExecutionOutcome(
        tool_status=tool_status,
        phase_status=PhaseStatus.PASSED,
        job_status=JobStatus.COMPLETED,
        acceptance_status=AcceptanceStatus.PASSED,
        tool_outcomes=outcomes,
        failed_tools=failed_tools,
        incomplete_tools=incomplete_tools,
        missing_required_capabilities=missing,
        reasons=tuple(reasons),
    )


__all__ = [
    "AcceptanceStatus",
    "ExecutionOutcome",
    "JobStatus",
    "PhaseStatus",
    "ToolOutcome",
    "ToolStatus",
    "reduce_execution_outcome",
]
