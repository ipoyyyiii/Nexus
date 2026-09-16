"""Evidence-based acceptance evaluator for Phase 1 Execution Foundation.

This module intentionally contains no network calls and no inferred success.
The live runner supplies durable rows and preflight results; this evaluator
turns them into a reproducible pass/fail decision for 1A-1F.
"""

from __future__ import annotations

from collections.abc import Iterable as IterableABC
from urllib.parse import urlsplit, urlunsplit
from typing import Any, Dict, Mapping, Optional, Sequence


_KNOWN_SKIP_CLASSES = {
    "not_applicable",
    "policy_blocked",
    "capability_disabled",
    "dependency_unavailable",
    "operator_cancelled",
    "not_scheduled",
    "approval_blocked",
    "budget_or_cancelled",
    "unavailable",
}


def _error_value(error: Any, key: str, default: Any = None) -> Any:
    if isinstance(error, Mapping):
        return error.get(key, default)
    return getattr(error, key, default)


def _error_items(errors: Any) -> list[Any]:
    """Normalize the two durable error shapes without losing fail-closedness.

    Structured rows normally store ``errors`` as a list, while older rows and
    a few adapters store one error object directly.  Iterating a mapping would
    yield its keys and silently make a retryable error look non-retryable, so a
    mapping is deliberately treated as one error item.  Strings are also kept
    as one opaque item rather than expanded character-by-character.
    """
    if errors is None:
        return []
    if isinstance(errors, Mapping):
        return [errors] if errors else []
    if isinstance(errors, (str, bytes)):
        return [errors]
    if isinstance(errors, IterableABC):
        return list(errors)
    return [errors]


def _string_items(values: Any) -> list[str]:
    """Normalize diagnostic collections without splitting scalar messages."""
    if values is None:
        return []
    if isinstance(values, Mapping):
        return [str(values)]
    if isinstance(values, (str, bytes)):
        return [str(values)]
    if isinstance(values, IterableABC):
        return [str(item) for item in values]
    return [str(values)]


def _explicit_true(value: Any) -> bool:
    """Interpret a persisted boolean without treating ``"false"`` as true."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().casefold() in {"true", "1", "yes"}
    return value == 1


def _canonical_target(target: Any) -> str:
    """Return a conservative comparison form for a tool target.

    Recovery is allowed to close a historical failure only when the retry was
    aimed at the same target.  The comparison removes URL presentation-only
    differences (scheme/hostname case, default HTTP(S) port, empty root path,
    and fragments) but preserves path, query, non-default port, and user-info.
    That avoids treating two distinct application routes as the same target.
    """
    raw = str(target or "").strip()
    if not raw:
        return ""

    try:
        parsed = urlsplit(raw)
    except ValueError:
        return raw

    if not parsed.scheme or not parsed.netloc:
        # Non-URL targets (for example a logical lab identifier) have no safe
        # generic normalization beyond whitespace trimming.
        return raw

    scheme = parsed.scheme.casefold()
    try:
        hostname = parsed.hostname
        if not hostname:
            return raw
        try:
            hostname = hostname.encode("idna").decode("ascii")
        except UnicodeError:
            hostname = hostname.casefold()
        hostname = hostname.casefold().rstrip(".")

        if ":" in hostname and not hostname.startswith("["):
            host = f"[{hostname}]"
        else:
            host = hostname

        try:
            port = parsed.port
        except ValueError:
            return raw

        if port is not None and not (
            (scheme == "http" and port == 80)
            or (scheme == "https" and port == 443)
        ):
            host = f"{host}:{port}"

        # Preserve user-info exactly if a caller supplied it.  It is unusual
        # for a target, but dropping it would make distinct authority strings
        # compare equal.
        if "@" in parsed.netloc:
            host = f"{parsed.netloc.rsplit('@', 1)[0]}@{host}"

        path = parsed.path or "/"
        return urlunsplit((scheme, host, path, parsed.query, ""))
    except (AttributeError, UnicodeError, ValueError):
        return raw


def _check(
    checks: list[Dict[str, Any]],
    name: str,
    passed: bool,
    reason: str,
    *,
    actual: Any = None,
    required: bool = True,
) -> None:
    checks.append({
        "name": name,
        "passed": bool(passed),
        "required": bool(required),
        "actual": actual,
        "reason": str(reason)[:1000],
    })


def evaluate_phase1_acceptance(
    *,
    preflight: Optional[Mapping[str, Any]] = None,
    tool_runs: Sequence[Mapping[str, Any]] = (),
    reasoning_cycles: Sequence[Mapping[str, Any]] = (),
    model_calls: Sequence[Mapping[str, Any]] = (),
    model_action_traces: Sequence[Mapping[str, Any]] = (),
    candidates: Sequence[Mapping[str, Any]] = (),
    validation_errors: Sequence[str] = (),
    report: Optional[Mapping[str, Any]] = None,
    recovery_test_passed: bool = False,
    dynamic_execution_proven: bool = False,
    legacy_provider_errors: Sequence[str] = (),
    candidate_evidence_verified: Optional[Mapping[str, bool]] = None,
    coverage_queue: Optional[Any] = None,
    coverage_required: bool = False,
) -> Dict[str, Any]:
    """Evaluate the full execution-foundation gate without false positives.

    Optional tools may be skipped, but a skip is acceptable only when it is
    typed.  A partial result from an actually scheduled tool remains a gate
    failure; changing a status label cannot make incomplete execution pass.
    """
    checks: list[Dict[str, Any]] = []
    preflight = dict(preflight or {})
    report = dict(report or {})
    runs = [dict(item or {}) for item in tool_runs]
    authoritative = [
        item for item in runs
        if str(item.get("category") or "") != "phase_narrative"
        and not str(item.get("tool_name") or "").startswith("phase:")
    ]

    _check(
        checks,
        "preflight_ready",
        all(bool(preflight.get(key)) for key in ("api_ready", "worker_ready", "target_ready", "provider_ready")),
        "API, worker, target, and reasoning provider must all pass preflight.",
        actual={key: bool(preflight.get(key)) for key in ("api_ready", "worker_ready", "target_ready", "provider_ready")},
    )
    _check(
        checks,
        "no_private_ip_rejection",
        not any(
            _error_value(error, "code", "") == "private_ip_rejected"
            for row in authoritative
            for error in _error_items(row.get("errors"))
        ),
        "No authoritative execution may be rejected by the configured local-lab scope.",
    )

    runs_by_id = {
        str(row.get("tool_run_id") or ""): row
        for row in authoritative
        if str(row.get("tool_run_id") or "")
    }

    def _retryable(row: Mapping[str, Any]) -> bool:
        return any(
            _explicit_true(_error_value(error, "retryable", False))
            for error in _error_items(row.get("errors"))
        )

    def _container(row: Mapping[str, Any], key: str) -> Mapping[str, Any]:
        value = row.get(key)
        return value if isinstance(value, Mapping) else {}

    def _row_value(row: Mapping[str, Any], *keys: str) -> Any:
        """Read identity fields from the durable row without guessing values."""
        containers = [
            row,
            _container(row, "metadata"),
            _container(row, "metrics"),
            _container(row, "context"),
        ]
        for container in containers:
            for key in keys:
                value = container.get(key)
                if value is not None and str(value).strip():
                    return value
        return None

    def _identifier(value: Any) -> str:
        if value is None or isinstance(value, (Mapping, list, tuple, set)):
            return ""
        if isinstance(value, bool):
            return ""
        return str(value).strip()

    def _row_target(row: Mapping[str, Any]) -> str:
        return _identifier(_row_value(row, "target", "target_url"))

    def _row_session(row: Mapping[str, Any]) -> str:
        return _identifier(_row_value(row, "session_id"))

    def _recovery_payload(row: Mapping[str, Any]) -> tuple[dict[str, Any], bool]:
        """Return recovery metadata and whether a recovery marker was present."""
        containers = [
            row,
            _container(row, "metrics"),
            _container(row, "metadata"),
        ]
        for container in containers:
            for key in ("recovery", "recovery_lineage"):
                if key not in container:
                    continue
                value = container.get(key)
                if isinstance(value, Mapping):
                    return dict(value), True
                return {}, True
        return {}, False

    def _recovery_value(
        recovery: Mapping[str, Any],
        *keys: str,
    ) -> Any:
        lineage = recovery.get("lineage")
        containers = [
            recovery,
            lineage if isinstance(lineage, Mapping) else {},
        ]
        for container in containers:
            for key in keys:
                value = container.get(key)
                if value is not None and str(value).strip():
                    return value
        return None

    def _validate_tool_recovery(
        row: Mapping[str, Any],
    ) -> tuple[Optional[str], dict[str, Any]]:
        """Validate one explicit recovery lineage, conservatively.

        A successful row never heals a historical failure merely because it
        appears later in the input or uses the same tool name.  The success
        must explicitly reference the failed run, and any available session,
        tool, and target lineage must agree exactly after safe target
        canonicalization.
        """
        recovery, marker_present = _recovery_payload(row)
        current_id = _identifier(row.get("tool_run_id"))
        details: dict[str, Any] = {
            "recovered_run_id": current_id,
            "valid": False,
        }
        if not marker_present:
            return None, details

        prior_id = _identifier(
            _recovery_value(
                recovery,
                "recovered_from_run_id",
                "recovery_of_run_id",
                "parent_tool_run_id",
                "parent_run_id",
            )
        )
        details["recovered_from_run_id"] = prior_id
        if not prior_id:
            details["reason"] = "missing_recovery_parent_run_id"
            return None, details
        if not current_id:
            details["reason"] = "missing_recovery_run_id"
            return None, details

        prior = runs_by_id.get(prior_id)
        if prior is None:
            details["reason"] = "recovery_parent_run_not_found"
            return None, details

        prior_status = str(prior.get("status") or "").lower()
        if prior_status not in {"failed", "error", "partial"}:
            details["reason"] = "recovery_parent_not_failed"
            return None, details
        if not _retryable(prior):
            details["reason"] = "recovery_parent_not_retryable"
            return None, details
        if str(row.get("status") or "").lower() != "succeeded":
            details["reason"] = "recovery_success_not_succeeded"
            return None, details
        if _error_items(row.get("errors")):
            details["reason"] = "recovery_success_contains_errors"
            return None, details

        current_tool = _identifier(row.get("tool_name"))
        prior_tool = _identifier(prior.get("tool_name"))
        lineage_tool = _identifier(
            _recovery_value(
                recovery,
                "recovered_from_tool_name",
                "recovery_tool_name",
                "parent_tool_name",
                "tool_name",
            )
        )
        details.update({
            "tool_name": current_tool,
            "prior_tool_name": prior_tool,
        })
        if not current_tool or not prior_tool or current_tool != prior_tool:
            details["reason"] = "recovery_tool_mismatch"
            return None, details
        if lineage_tool and lineage_tool != prior_tool:
            details["reason"] = "recovery_lineage_tool_mismatch"
            return None, details

        current_target = _row_target(row)
        prior_target = _row_target(prior)
        lineage_target = _identifier(
            _recovery_value(
                recovery,
                "recovered_from_target",
                "prior_target",
                "target",
            )
        )
        current_canonical_target = _canonical_target(current_target)
        prior_canonical_target = _canonical_target(prior_target)
        details.update({
            "target": current_canonical_target,
            "prior_target": prior_canonical_target,
        })
        if (
            not current_canonical_target
            or not prior_canonical_target
            or current_canonical_target != prior_canonical_target
        ):
            details["reason"] = "recovery_target_mismatch"
            return None, details
        if lineage_target and _canonical_target(lineage_target) != prior_canonical_target:
            details["reason"] = "recovery_lineage_target_mismatch"
            return None, details

        current_session = _row_session(row)
        prior_session = _row_session(prior)
        lineage_session = _identifier(
            _recovery_value(
                recovery,
                "recovered_from_session_id",
                "parent_session_id",
                "session_id",
            )
        )
        details.update({
            "session_id": current_session,
            "prior_session_id": prior_session,
        })
        # Existing legacy fixtures have no session fields at all.  If any
        # session identity is present, however, all sides must be present and
        # equal; partial identity is not sufficient to close a failure.
        if current_session or prior_session or lineage_session:
            if not current_session or not prior_session:
                details["reason"] = "recovery_session_lineage_incomplete"
                return None, details
            if current_session != prior_session:
                details["reason"] = "recovery_session_mismatch"
                return None, details
            if lineage_session and lineage_session != prior_session:
                details["reason"] = "recovery_lineage_session_mismatch"
                return None, details

        lineage_run_id = _identifier(
            _recovery_value(recovery, "recovery_run_id", "current_run_id")
        )
        if lineage_run_id and lineage_run_id != current_id:
            details["reason"] = "recovery_lineage_run_mismatch"
            return None, details

        details["valid"] = True
        return prior_id, details

    recovery_links: list[dict[str, Any]] = []
    recovery_rejections: list[dict[str, Any]] = []
    recovered_ids: set[str] = set()
    for row in authoritative:
        prior_id, details = _validate_tool_recovery(row)
        if prior_id:
            recovered_ids.add(prior_id)
            recovery_links.append({
                "recovered_run_id": str(row.get("tool_run_id") or ""),
                "recovered_from_run_id": prior_id,
                "target": details.get("target", ""),
                "session_id": details.get("session_id", ""),
            })
        elif details.get("reason"):
            recovery_rejections.append(details)

    failed = [
        row for row in authoritative
        if str(row.get("status") or "").lower() in {"failed", "error"}
        and str(row.get("tool_run_id") or "") not in recovered_ids
    ]
    partial = [
        row for row in authoritative
        if str(row.get("status") or "").lower() == "partial"
        and str(row.get("tool_run_id") or "") not in recovered_ids
    ]
    recovered_historical_failures = [
        row for row in authoritative
        if str(row.get("tool_run_id") or "") in recovered_ids
        and str(row.get("status") or "").lower() in {"failed", "error", "partial"}
    ]
    untyped_skips = []
    invalid_skip_classes = []
    required_skips = []
    for row in authoritative:
        if str(row.get("status") or "").lower() != "skipped":
            continue
        metrics = row.get("metrics") or {}
        reason = str(metrics.get("skip_reason") or "").strip()
        skip_class = str(metrics.get("skip_class") or "").strip()
        if not reason:
            untyped_skips.append(str(row.get("tool_name") or "unknown"))
        if skip_class not in _KNOWN_SKIP_CLASSES:
            invalid_skip_classes.append(str(row.get("tool_name") or "unknown"))
        if bool(metrics.get("coverage_required", True)):
            required_skips.append(str(row.get("tool_name") or "unknown"))

    _check(
        checks,
        "required_tools_no_failed_runs",
        not failed,
        "Every scheduled required tool must finish without a hard failure.",
        actual=[str(row.get("tool_name") or "unknown") for row in failed],
    )
    _check(
        checks,
        "scheduled_tools_no_partial_runs",
        not partial,
        "Every scheduled tool must complete; partial is not a successful execution foundation.",
        actual=[str(row.get("tool_name") or "unknown") for row in partial],
    )
    _check(
        checks,
        "skip_diagnostics_typed",
        not untyped_skips and not invalid_skip_classes and not required_skips,
        "Every skipped result must include a recognized reason/class and cannot omit required coverage.",
        actual={"missing_reason": untyped_skips, "invalid_class": invalid_skip_classes, "required_skip": required_skips},
    )

    retryable_failure_rows = [
        row for row in authoritative
        if str(row.get("status") or "").lower() in {"failed", "error", "partial"}
        and _retryable(row)
    ]
    recovery_required = bool(retryable_failure_rows)
    recovered = bool(recovery_links)
    recovery_gate_passed = (
        not recovery_required
        or bool(recovery_test_passed and recovered)
    )
    _check(
        checks,
        "retry_recovery_durable",
        recovery_gate_passed,
        "When a retryable failure occurs, it must be followed by a success linked to its prior run and verified by the recovery fixture; with no retryable failure, this check is not applicable.",
        actual={
            "fixture": recovery_test_passed,
            "durable_link": recovered,
            "required": recovery_required,
            "not_applicable": not recovery_required,
            "retryable_failure_run_ids": [
                str(row.get("tool_run_id") or "unknown")
                for row in retryable_failure_rows
            ],
            "links": recovery_links,
            "rejected_links": recovery_rejections,
            "recovered_historical_failure_run_ids": [
                str(row.get("tool_run_id") or "unknown")
                for row in recovered_historical_failures
            ],
            "unresolved_failure_run_ids": [
                str(row.get("tool_run_id") or "unknown")
                for row in [*failed, *partial]
            ],
        },
    )

    cycle_rows = [
        item.get("cycle") if isinstance(item.get("cycle"), Mapping) else item
        for item in reasoning_cycles
    ]
    cycles_by_id = {
        str(item.get("cycle_id") or ""): item
        for item in cycle_rows
        if str(item.get("cycle_id") or "")
    }
    failed_cycle_ids = {
        str(item.get("cycle_id") or "")
        for item in cycle_rows
        if str(item.get("cycle_id") or "")
        and str(item.get("status") or "").lower() in {
            "failed", "error", "partial", "cancelled",
        }
    }
    recovered_cycle_ids = set()
    for item in reasoning_cycles:
        recovery = item.get("recovery") or {}
        if not recovery:
            recovery = ((item.get("cycle") or {}).get("budget_snapshot") or {}).get("recovery") or {}
        current_cycle_id = str(
            (item.get("cycle") or {}).get("cycle_id")
            or item.get("cycle_id")
            or ""
        )
        current_cycle = cycles_by_id.get(current_cycle_id, {})
        current_status = str(current_cycle.get("status") or "").lower()
        if current_status not in {"succeeded", "stopped"}:
            continue
        recovered_cycle_ids.update(
            str(value)
            for value in (recovery.get("recovered_from_cycle_ids") or [])
            if str(value) in failed_cycle_ids
        )
    unresolved_cycles = sorted(failed_cycle_ids - recovered_cycle_ids)
    _check(
        checks,
        "ai_cycles_durable",
        bool(reasoning_cycles) and not unresolved_cycles,
        "AI reasoning cycles must be durable; a transient failed cycle is acceptable only with a later durable recovery link.",
        actual={"count": len(reasoning_cycles), "unresolved_failed_cycles": unresolved_cycles},
    )
    call_rows = [dict(item or {}) for item in model_calls]
    successful_call_ids = {
        str(item.get("call_id") or "")
        for item in call_rows
        if str(item.get("status") or "").lower() == "succeeded"
    }
    call_positions = {
        str(item.get("call_id") or ""): index
        for index, item in enumerate(call_rows)
        if str(item.get("call_id") or "")
    }
    unresolved_model_failures = [
        str(item.get("call_id") or item.get("model_id") or "unknown")
        for index, item in enumerate(call_rows)
        if str(item.get("status") or "").lower() in {
            "failed", "error", "partial", "cancelled",
        }
        and not (
            str((item.get("metadata") or {}).get("recovered_by_call_id") or "") in successful_call_ids
            and call_positions.get(
                str((item.get("metadata") or {}).get("recovered_by_call_id") or ""),
                -1,
            ) > index
        )
    ]
    _check(
        checks,
        "ai_calls_durable",
        bool(model_calls) and bool(successful_call_ids) and not unresolved_model_failures,
        "Every authoritative model call must be durable; failed attempts must link to a later successful provider fallback.",
        actual={
            "count": len(model_calls),
            "statuses": sorted({str(item.get("status") or "") for item in model_calls}),
            "unresolved_failures": unresolved_model_failures,
        },
    )
    orphan_traces = [
        str(item.get("trace_id") or item.get("action_id") or "unknown")
        for item in model_action_traces
        if str(item.get("cycle_id") or "")
        and str(item.get("cycle_id")) not in cycles_by_id
    ]
    _check(
        checks,
        "model_action_traces_durable",
        bool(model_action_traces) and not orphan_traces and all(
            str(item.get("cycle_id") or "") for item in model_action_traces
        ),
        "At least one model action trace must be durably linked to an existing execution cycle.",
        actual={"count": len(model_action_traces), "orphan_traces": orphan_traces},
    )

    missing_dispatch_outcomes = []
    for item in model_action_traces:
        if not isinstance(item, Mapping) or not bool(item.get("valid")):
            continue
        action = item.get("action") or {}
        if not isinstance(action, Mapping):
            action = {}
        action_status = str(action.get("status") or item.get("status") or "").lower()
        if action_status in {"accepted", "completed"}:
            dispatch_outcome = (action.get("metadata") or {}).get("dispatch_outcome")
            if not isinstance(dispatch_outcome, Mapping) or not dispatch_outcome:
                missing_dispatch_outcomes.append(
                    str(item.get("action_id") or item.get("trace_id") or "unknown")
                )
    _check(
        checks,
        "model_dispatch_outcomes_durable",
        not missing_dispatch_outcomes,
        "Every accepted model action trace must retain its real dispatch outcome or rejection metadata.",
        actual=missing_dispatch_outcomes,
    )

    _check(
        checks,
        "dynamic_execution_proven",
        bool(dynamic_execution_proven),
        "The no-fixed-cap contract must be proven by a test that preserves all model actions beyond the historical cap.",
    )
    queue_metrics: Dict[str, Any] = {}
    if coverage_queue is not None:
        if isinstance(coverage_queue, Mapping):
            raw_summary = coverage_queue.get("summary") if isinstance(coverage_queue.get("summary"), Mapping) else coverage_queue
            queue_metrics = dict(raw_summary or {})
            queue_items = [dict(item or {}) for item in (coverage_queue.get("items") or []) if isinstance(item, Mapping)]
            if "unaccounted_items" in coverage_queue:
                unaccounted = int(coverage_queue.get("unaccounted_items") or 0)
            else:
                unaccounted = int(
                    queue_metrics.get(
                        "unaccounted",
                        queue_metrics.get("unresolved", 0),
                    )
                    or 0
                )
        else:
            queue_items = [dict(item or {}) for item in coverage_queue if isinstance(item, Mapping)]
            queue_metrics = {
                "total": len(queue_items),
                "runnable": sum(1 for item in queue_items if str(item.get("status") or "") in {"queued", "requeue", "inconclusive"}),
                "in_progress": sum(1 for item in queue_items if str(item.get("status") or "") == "in_progress"),
                "failed": sum(1 for item in queue_items if str(item.get("status") or "") == "failed"),
                "blocked": sum(1 for item in queue_items if str(item.get("status") or "") == "blocked"),
                "inconclusive": sum(1 for item in queue_items if str(item.get("status") or "") == "inconclusive"),
            }
            unaccounted = int(
                queue_metrics.get("runnable", 0)
                + queue_metrics.get("in_progress", 0)
            )
        queue_metrics["unaccounted_items"] = unaccounted
        queue_metrics["unaccounted"] = unaccounted
        queue_metrics["accounted"] = max(
            0,
            int(queue_metrics.get("total", 0) or 0) - unaccounted,
        )
        # The gate requires every discovered item to reach an execution
        # outcome: no runnable, in-progress, inconclusive, or unaccounted work
        # may remain. Failed/blocked items are accounted-for debt — they were
        # attempted and typed, so they no longer block closure; the separate
        # required_tools_no_failed_runs gate still fails the run when an
        # authoritative tool actually failed.
        queue_complete = (
            bool(queue_metrics.get("total", 0))
            and int(queue_metrics.get("runnable", 0) or 0) == 0
            and int(queue_metrics.get("in_progress", 0) or 0) == 0
            and int(queue_metrics.get("inconclusive", 0) or 0) == 0
            and int(queue_metrics.get("unaccounted_items", 0) or 0) == 0
        )
        queue_metrics["failed_items"] = int(queue_metrics.get("failed", 0) or 0)
        queue_metrics["blocked_items"] = int(queue_metrics.get("blocked", 0) or 0)
        _check(
            checks,
            "coverage_work_queue_accounted",
            queue_complete,
            "Every discovered coverage work item must be durably accounted for before the execution-foundation run can pass.",
            actual=queue_metrics,
        )
    elif coverage_required:
        _check(
            checks,
            "coverage_work_queue_present",
            False,
            "The production acceptance path must provide the final target-scoped coverage queue projection.",
            actual=None,
        )
    validation_error_items = _string_items(validation_errors)
    _check(
        checks,
        "validation_persistence_clean",
        not validation_error_items,
        "No validation trace persistence error may occur.",
        actual=validation_error_items,
    )

    validated_without_evidence = []
    for item in candidates:
        if str(item.get("status") or "").lower() != "validated":
            continue
        candidate_id = str(item.get("candidate_id") or "unknown")
        metadata = item.get("metadata") if isinstance(item.get("metadata"), Mapping) else {}
        evidence_ids = (
            item.get("evidence_ids")
            or metadata.get("evidence_ids")
            or item.get("observation_ids")
            or []
        )
        # IDs embedded in a candidate row are only claims. The live adapter
        # must additionally verify that every ID resolves to an observation
        # linked to this candidate and owned by the same session.
        durable_verified = bool(
            candidate_evidence_verified is not None
            and candidate_evidence_verified.get(candidate_id) is True
        )
        if not evidence_ids or not durable_verified:
            validated_without_evidence.append(candidate_id)
    _check(
        checks,
        "validated_candidates_have_evidence",
        not validated_without_evidence,
        "Every validated candidate must retain evidence references that were resolved against durable same-session observations.",
        actual=validated_without_evidence,
    )

    quality = report.get("report_quality") or {}
    quality_gates = quality.get("gates") if isinstance(quality.get("gates"), Mapping) else {}
    empty_no_finding_artifact = (
        quality.get("artifact_status") == "complete"
        and int(quality.get("redaction_leaks") or 0) == 0
        and int(quality.get("claim_count") or 0) == 0
        and int(quality.get("validated_candidate_count") or 0) == 0
        and not _string_items(quality.get("source_errors"))
    )
    legacy_report_ready = (
        quality.get("status") == "ready"
        and float(quality.get("quality_score") or 0) == 1.0
        and int(quality.get("redaction_leaks") or 0) == 0
    )
    strict_report_ready = (
        (
            legacy_report_ready
            or empty_no_finding_artifact
        )
        and bool(
            quality_gates.get(
                "artifact_complete",
                quality.get("artifact_status") == "complete",
            )
        )
    )
    # The optional coverage gate is used by the production acceptance path.
    # Keep the historical evaluator fixture contract intact when callers do
    # not opt into that stricter artifact requirement.
    report_ready = strict_report_ready if coverage_required else legacy_report_ready
    _check(
        checks,
        "report_ready_and_grounded",
        report_ready,
        "The report artifact must be complete and redaction-clean. A complete no-finding artifact is accepted as an execution result, not as proof that the target is clean.",
        actual={**quality, "empty_no_finding_artifact": empty_no_finding_artifact},
    )
    _check(
        checks,
        "legacy_provider_path_clean",
        not _string_items(legacy_provider_errors),
        "The authoritative path may not contain legacy assessor/provider errors.",
        actual=_string_items(legacy_provider_errors),
    )

    required_checks = [item for item in checks if item["required"]]
    passed = bool(required_checks) and all(item["passed"] for item in required_checks)
    return {
        "status": "pass" if passed else "fail",
        "phase": "1",
        "subphase": "execution_foundation",
        "gate": "1F",
        "checks": checks,
        "metrics": {
            "authoritative_tool_runs": len(authoritative),
            "failed_runs": len(failed),
            "partial_runs": len(partial),
            "recovered_historical_failures": len(recovered_historical_failures),
            "unresolved_failure_runs": len(failed) + len(partial),
            "recovery_links": len(recovery_links),
            "recovery_rejections": len(recovery_rejections),
            "recovery_required": recovery_required,
            "recovery_not_applicable": not recovery_required,
            "recovered_historical_failure_run_ids": [
                str(row.get("tool_run_id") or "unknown")
                for row in recovered_historical_failures
            ],
            "unresolved_failure_run_ids": [
                str(row.get("tool_run_id") or "unknown")
                for row in [*failed, *partial]
            ],
            "typed_skip_count": sum(
                1
                for item in authoritative
                if str(item.get("status") or "").lower() == "skipped"
                and str((item.get("metrics") or {}).get("skip_reason") or "").strip()
                and str((item.get("metrics") or {}).get("skip_class") or "").strip() in _KNOWN_SKIP_CLASSES
                and not bool((item.get("metrics") or {}).get("coverage_required", True))
            ),
            "reasoning_cycles": len(reasoning_cycles),
            "model_calls": len(model_calls),
            "model_action_traces": len(model_action_traces),
            "coverage_work_queue": queue_metrics or None,
            "coverage_required": bool(coverage_required),
            "validated_candidates": sum(
                1 for item in candidates if str(item.get("status") or "").lower() == "validated"
            ),
        },
    }


__all__ = ["evaluate_phase1_acceptance"]
