"""Mission-level lane, budget, and dispatch policy for Phase 2C."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping


def _mapping(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    if hasattr(value, "model_dump"):
        try:
            dumped = value.model_dump(mode="json")
            if isinstance(dumped, Mapping):
                return dumped
        except Exception:
            pass
    if hasattr(value, "__dict__"):
        return vars(value)
    return {}


def _text(value: Any, limit: int = 500) -> str:
    return str(value or "").strip()[:limit]


def _values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return list(value)
    return [value]


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on", "enabled"}
    return bool(value)


def _bounded_int(value: Any, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return default


def _bounded_float(value: Any, default: float, low: float, high: float) -> float:
    try:
        return max(low, min(high, float(value)))
    except (TypeError, ValueError):
        return default


DEFAULT_LANES = {
    "perimeter": True,
    "browser": True,
    "content": True,
    "application": True,
    "historical": False,
}
DEFAULT_APPROVAL_TOOLS = (
    "param_discovery_post",
    "dir_bruteforce_scanner",
    "graphql_tester",
    "open_redirect_scanner",
)


@dataclass(frozen=True)
class ScanPolicyV1:
    policy_id: str = ""
    max_tools: int = 64
    max_runs: int = 128
    mission_timeout_seconds: int = 1800
    max_endpoints: int = 100
    max_depth: int = 2
    max_followups_per_endpoint: int = 8
    lane_allows: dict[str, bool] = field(default_factory=lambda: dict(DEFAULT_LANES))
    waf_mode: str = "passive"
    waf_max_requests: int = 50
    stop_on_429: bool = True
    stop_on_error_spike: bool = True
    approval_tools: tuple[str, ...] = DEFAULT_APPROVAL_TOOLS
    rate_limit: float = 2.0
    burst: int = 4

    def __post_init__(self) -> None:
        object.__setattr__(self, "policy_id", _text(self.policy_id, 120))
        for field_name, default, low, high in (
            ("max_tools", 64, 1, 10000),
            ("max_runs", 128, 1, 100000),
            ("mission_timeout_seconds", 1800, 1, 86400),
            ("max_endpoints", 100, 1, 100000),
            ("max_depth", 2, 0, 100),
            ("max_followups_per_endpoint", 8, 0, 1000),
            ("waf_max_requests", 50, 1, 200),
            ("burst", 4, 1, 1000),
        ):
            object.__setattr__(self, field_name, _bounded_int(getattr(self, field_name), default, low, high))
        object.__setattr__(self, "waf_mode", _text(self.waf_mode or "passive", 30).lower())
        if self.waf_mode not in {"disabled", "passive", "active"}:
            object.__setattr__(self, "waf_mode", "passive")
        object.__setattr__(self, "stop_on_429", _bool(self.stop_on_429, True))
        object.__setattr__(self, "stop_on_error_spike", _bool(self.stop_on_error_spike, True))
        object.__setattr__(self, "rate_limit", _bounded_float(self.rate_limit, 2.0, 0.05, 2.0))
        lanes = {str(key).lower(): bool(value) for key, value in dict(self.lane_allows or {}).items()}
        for key, value in DEFAULT_LANES.items():
            lanes.setdefault(key, value)
        object.__setattr__(self, "lane_allows", lanes)
        approvals: list[str] = []
        for value in _values(self.approval_tools):
            item = _text(value, 200)
            if item and item not in approvals:
                approvals.append(item)
        object.__setattr__(self, "approval_tools", tuple(approvals))
        if not self.policy_id:
            material = self.to_dict(include_digest=False)
            digest = hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]
            object.__setattr__(self, "policy_id", f"spol_{digest}")

    @property
    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.to_dict(include_digest=False), sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def to_dict(self, *, include_digest: bool = True) -> dict[str, Any]:
        result = {
            "schema_version": "1.0",
            "policy_id": self.policy_id,
            "max_tools": self.max_tools,
            "max_runs": self.max_runs,
            "mission_timeout_seconds": self.mission_timeout_seconds,
            "max_endpoints": self.max_endpoints,
            "max_depth": self.max_depth,
            "max_followups_per_endpoint": self.max_followups_per_endpoint,
            "lane_allows": dict(self.lane_allows),
            "waf_mode": self.waf_mode,
            "waf_max_requests": self.waf_max_requests,
            "stop_on_429": self.stop_on_429,
            "stop_on_error_spike": self.stop_on_error_spike,
            "approval_tools": list(self.approval_tools),
            "rate_limit": self.rate_limit,
            "burst": self.burst,
        }
        if include_digest:
            result["digest"] = self.digest
        return result

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


def load_scan_policy(config: Any = None) -> ScanPolicyV1:
    """Load nested ``scan_policy`` configuration with bounded validation."""

    raw_config = _mapping(config)
    raw = _mapping(raw_config.get("scan_policy")) if "scan_policy" in raw_config else raw_config
    errors = validate_scan_policy(config)
    if errors:
        raise ValueError("; ".join(errors))
    lane_values = raw.get("lane_allows") or raw.get("lanes") or DEFAULT_LANES
    lanes = dict(DEFAULT_LANES)
    if isinstance(lane_values, Mapping):
        lanes.update({str(key).lower(): _bool(value) for key, value in lane_values.items()})
    return ScanPolicyV1(
        policy_id=_text(raw.get("policy_id"), 120),
        max_tools=_bounded_int(raw.get("max_tools"), 64, 1, 10000),
        max_runs=_bounded_int(raw.get("max_runs"), 128, 1, 100000),
        mission_timeout_seconds=_bounded_int(raw.get("mission_timeout_seconds"), 1800, 1, 86400),
        max_endpoints=_bounded_int(raw.get("max_endpoints"), 100, 1, 100000),
        max_depth=_bounded_int(raw.get("max_depth"), 2, 0, 100),
        max_followups_per_endpoint=_bounded_int(raw.get("max_followups_per_endpoint"), 8, 0, 1000),
        lane_allows=lanes,
        waf_mode=_text(raw.get("waf_mode") or "passive", 30),
        waf_max_requests=_bounded_int(raw.get("waf_max_requests"), 50, 1, 200),
        stop_on_429=_bool(raw.get("stop_on_429"), True),
        stop_on_error_spike=_bool(raw.get("stop_on_error_spike"), True),
        approval_tools=tuple(_text(item, 200) for item in _values(raw.get("approval_tools") or DEFAULT_APPROVAL_TOOLS) if _text(item, 200)),
        rate_limit=_bounded_float(raw.get("rate_limit"), 2.0, 0.05, 2.0),
        burst=_bounded_int(raw.get("burst"), 4, 1, 1000),
    )


def validate_scan_policy(config: Any) -> list[str]:
    """Return deterministic validation errors for a scan-policy config.

    The function is side-effect free and intentionally returns all errors so a
    config editor can show one complete diagnostic instead of failing on the
    first field.  ``load_scan_policy`` raises ``ValueError`` when this list is
    non-empty.
    """

    raw_config = _mapping(config)
    raw = _mapping(raw_config.get("scan_policy")) if "scan_policy" in raw_config else raw_config
    errors: list[str] = []
    integer_ranges = (
        ("max_tools", 1, 10000),
        ("max_runs", 1, 100000),
        ("mission_timeout_seconds", 1, 86400),
        ("max_endpoints", 1, 100000),
        ("max_depth", 0, 100),
        ("max_followups_per_endpoint", 0, 1000),
        ("waf_max_requests", 1, 200),
        ("burst", 1, 1000),
    )
    for name, low, high in integer_ranges:
        if name not in raw:
            continue
        try:
            value = int(raw[name])
        except (TypeError, ValueError):
            errors.append(f"{name}_invalid")
            continue
        if not low <= value <= high:
            errors.append(f"{name}_out_of_range")
    if "rate_limit" in raw:
        try:
            rate = float(raw["rate_limit"])
        except (TypeError, ValueError):
            errors.append("rate_limit_invalid")
        else:
            if not 0.05 <= rate <= 2.0:
                errors.append("rate_limit_out_of_range")
    if "waf_mode" in raw and _text(raw.get("waf_mode"), 30).lower() not in {"disabled", "passive", "active"}:
        errors.append("waf_mode_invalid")
    lanes = raw.get("lane_allows") or raw.get("lanes")
    if lanes is not None and not isinstance(lanes, Mapping):
        errors.append("lane_allows_invalid")
    elif isinstance(lanes, Mapping):
        unknown = sorted(str(key).lower() for key in lanes if str(key).lower() not in DEFAULT_LANES)
        if unknown:
            errors.append("lane_allows_unknown:" + ",".join(unknown))
    approvals = raw.get("approval_tools")
    if approvals is not None and not isinstance(approvals, (list, tuple, set, frozenset)):
        errors.append("approval_tools_invalid")
    return errors


def _row_data(row: Any) -> dict[str, Any]:
    if isinstance(row, dict):
        return row
    return dict(_mapping(row))


def _set_skip(row: dict[str, Any], reason: str, skip_class: str) -> dict[str, Any]:
    row["reason"] = reason
    row["skip_class"] = skip_class
    row["policy_blocked"] = True
    row["eligible"] = False
    return row


def apply_scan_policy_row(row: Any, policy: ScanPolicyV1, state: Any = None) -> dict[str, Any]:
    """Apply the locked policy precedence to one planned capability row."""

    if not isinstance(policy, ScanPolicyV1):
        policy = load_scan_policy(policy)
    item = _row_data(row)
    name = _text(item.get("tool_name") or item.get("public_name") or item.get("name"), 300)
    lane = _text(item.get("lane") or item.get("queue") or item.get("category") or "perimeter", 100).lower()

    if _bool(item.get("local_lab_only")) and not _bool(item.get("is_local_lab")):
        return _set_skip(item, "local_lab_not_applicable", "not_applicable")
    if _bool(item.get("tls_required")) and not _bool(item.get("tls_applicable"), True):
        return _set_skip(item, _text(item.get("tls_reason") or "tls_not_applicable_http"), "not_applicable")
    if _bool(item.get("waf_blocked")):
        return _set_skip(item, "waf_blocked", "policy_blocked")
    if _bool(item.get("waf_suppressed")) or (item.get("waf_mode") == "disabled" and lane == "perimeter"):
        return _set_skip(item, "waf_lane_disabled", "policy_blocked")
    if _bool(item.get("provider")) and not _bool(item.get("provider_enabled")):
        return _set_skip(item, "provider_disabled", "policy_blocked")
    if _bool(item.get("raw_network")) and not _bool(item.get("raw_network_enabled")):
        return _set_skip(item, "raw_network_disabled", "policy_blocked")
    if _bool(item.get("r2")) and not _bool(item.get("r2_enabled")):
        return _set_skip(item, "r2_disabled", "policy_blocked")
    if _bool(item.get("requires_approval")) and not _bool(item.get("approval_granted")):
        return _set_skip(item, "exact_approval_required", "approval_required")
    if _bool(item.get("technology_excluded")):
        return _set_skip(item, "tech_excluded", "not_applicable")
    if not policy.lane_allows.get(lane, False):
        return _set_skip(item, "scan_policy_lane_disabled", "policy_blocked")

    current = _mapping(state)
    try:
        tools = int(current.get("tool_count", current.get("unique_tools", 0)) or 0)
        runs = int(current.get("attempted", current.get("run_count", 0)) or 0)
    except (TypeError, ValueError):
        tools, runs = 0, 0
    if name and name not in set(str(value) for value in _values(current.get("planned_tools"))) and tools >= policy.max_tools:
        return _set_skip(item, "scan_policy_budget_exhausted", "budget_exhausted")
    if runs >= policy.max_runs:
        return _set_skip(item, "scan_policy_budget_exhausted", "budget_exhausted")
    item["reason"] = "eligible"
    item["skip_class"] = ""
    item["policy_blocked"] = False
    item["eligible"] = True
    return item


def evaluate_plan_against_policy(plan: Iterable[Any], policy: ScanPolicyV1) -> list[dict[str, Any]]:
    """Evaluate rows in place and return their auditable projections."""

    if not isinstance(policy, ScanPolicyV1):
        policy = load_scan_policy(policy)
    return [apply_scan_policy_row(row, policy) for row in plan]


def enforce_at_dispatch(task: Any, state: Any, policy: ScanPolicyV1) -> tuple[bool, str]:
    """Re-check budgets immediately before a task would be dispatched."""

    if not isinstance(policy, ScanPolicyV1):
        policy = load_scan_policy(policy)
    row = _row_data(task)
    current = _mapping(state)
    lane = _text(row.get("lane") or row.get("queue") or row.get("category") or "perimeter", 100).lower()
    if not policy.lane_allows.get(lane, False):
        return False, "scan_policy_lane_disabled"
    elapsed = current.get("elapsed_seconds")
    if elapsed is None and current.get("started_at"):
        try:
            elapsed = max(0.0, time.time() - float(current["started_at"]))
        except (TypeError, ValueError):
            elapsed = 0.0
    if elapsed is not None:
        try:
            if float(elapsed) >= policy.mission_timeout_seconds:
                return False, "scan_policy_budget_exhausted"
        except (TypeError, ValueError):
            pass
    try:
        executed_tools = {
            _text(value, 300)
            for value in _values(current.get("executed_tools"))
            if _text(value, 300)
        }
        tool_count = int(current.get("tool_count", current.get("unique_tools", len(executed_tools))) or 0)
        tool_name = _text(row.get("tool_name") or row.get("public_name") or row.get("name"), 300)
        if tool_count >= policy.max_tools and tool_name not in executed_tools:
            return False, "scan_policy_budget_exhausted"
        if int(current.get("attempted", current.get("run_count", 0)) or 0) >= policy.max_runs:
            return False, "scan_policy_budget_exhausted"
        endpoints = int(current.get("endpoint_count", 0) or 0)
        if endpoints > policy.max_endpoints:
            return False, "scan_policy_budget_exhausted"
        depth = int(row.get("depth", 0) or 0)
        if depth > policy.max_depth:
            return False, "scan_policy_budget_exhausted"
        followups = int(current.get("followups_for_endpoint", row.get("followups", 0)) or 0)
        if followups > policy.max_followups_per_endpoint:
            return False, "scan_policy_budget_exhausted"
    except (TypeError, ValueError):
        return False, "scan_policy_invalid_state"
    return True, "eligible"


__all__ = [
    "ScanPolicyV1",
    "load_scan_policy",
    "validate_scan_policy",
    "apply_scan_policy_row",
    "evaluate_plan_against_policy",
    "enforce_at_dispatch",
]
