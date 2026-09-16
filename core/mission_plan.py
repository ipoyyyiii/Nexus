"""Declarative mission snapshots and delta re-audit records for Phase 2C."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Optional, Tuple
from urllib.parse import urlsplit, urlunsplit

from core.redact import redact


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _text(value: Any, limit: int = 4000) -> str:
    return str(value or "").strip()[:limit]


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


def _values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return list(value)
    return [value]


def _unique(values: Iterable[Any], limit: int = 10000) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        item = _text(value, 8000)
        if item and item not in seen:
            seen.add(item)
            result.append(item)
        if len(result) >= limit:
            break
    return tuple(result)


def _identifier(value: Any, *keys: str) -> str:
    data = _mapping(value)
    for key in keys:
        if data.get(key):
            return _text(data[key], 500)
    return _text(value, 500) if isinstance(value, str) else ""


def _endpoint_key(value: Any) -> str:
    data = _mapping(value)
    raw = _text(data.get("url") or data.get("endpoint_url") or data.get("target_url") or value, 8000)
    method = _text(data.get("method") or "GET", 20).upper()
    # Queue and planner callers commonly serialize endpoints as ``METHOD URL``.
    # Parse that representation once instead of duplicating the method prefix.
    if not data and " " in raw:
        prefix, remainder = raw.split(" ", 1)
        if prefix.upper() in {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"} and remainder.strip():
            method = prefix.upper()
            raw = remainder.strip()
    url = raw
    try:
        parsed = urlsplit(url)
        if parsed.scheme and parsed.netloc:
            path = parsed.path or "/"
            query = parsed.query
            url = urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), path, query, ""))
    except ValueError:
        pass
    return f"{method} {url}".strip()


def _id_from_policy(value: Any, *keys: str) -> str:
    return _identifier(value, *keys)


def _digest(material: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(material, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class MissionPlanV1:
    mission_id: str = ""
    parent_mission_id: str = ""
    target: str = ""
    scan_context_id: str = ""
    attack_policy_id: str = ""
    scan_policy_id: str = ""
    planned_tools: Tuple[str, ...] = ()
    planned_endpoints: Tuple[str, ...] = ()
    digest: str = ""
    created_at: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "mission_id", _text(self.mission_id or f"mission_{uuid.uuid4().hex}", 120))
        object.__setattr__(self, "parent_mission_id", _text(self.parent_mission_id, 120))
        object.__setattr__(self, "target", redact(_text(self.target, 8000)))
        object.__setattr__(self, "scan_context_id", _text(self.scan_context_id, 120))
        object.__setattr__(self, "attack_policy_id", _text(self.attack_policy_id, 120))
        object.__setattr__(self, "scan_policy_id", _text(self.scan_policy_id, 120))
        object.__setattr__(self, "planned_tools", _unique(self.planned_tools))
        object.__setattr__(self, "planned_endpoints", _unique(self.planned_endpoints))
        object.__setattr__(self, "created_at", _text(self.created_at or _now(), 100))
        if not self.digest:
            object.__setattr__(self, "digest", _digest(self._material()))
        else:
            object.__setattr__(self, "digest", _text(self.digest, 128))

    def _material(self) -> dict[str, Any]:
        return {
            "mission_id": self.mission_id,
            "parent_mission_id": self.parent_mission_id,
            "target": self.target,
            "scan_context_id": self.scan_context_id,
            "attack_policy_id": self.attack_policy_id,
            "scan_policy_id": self.scan_policy_id,
            "planned_tools": list(self.planned_tools),
            "planned_endpoints": list(self.planned_endpoints),
        }

    def to_dict(self) -> dict[str, Any]:
        result = self._material()
        result.update({"schema_version": "1.0", "digest": self.digest, "created_at": self.created_at})
        return result

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


@dataclass(frozen=True)
class MissionDeltaV1:
    delta_id: str = ""
    parent_mission_id: str = ""
    mission_id: str = ""
    added_endpoints: Tuple[str, ...] = ()
    removed_endpoints: Tuple[str, ...] = ()
    retested: Tuple[str, ...] = ()
    carried_skips: Tuple[str, ...] = ()
    digest: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "delta_id", _text(self.delta_id or f"delta_{uuid.uuid4().hex}", 120))
        object.__setattr__(self, "parent_mission_id", _text(self.parent_mission_id, 120))
        object.__setattr__(self, "mission_id", _text(self.mission_id, 120))
        for field_name in ("added_endpoints", "removed_endpoints", "retested", "carried_skips"):
            object.__setattr__(self, field_name, _unique(getattr(self, field_name)))
        if not self.digest:
            material = {
                "parent_mission_id": self.parent_mission_id,
                "mission_id": self.mission_id,
                "added_endpoints": list(self.added_endpoints),
                "removed_endpoints": list(self.removed_endpoints),
                "retested": list(self.retested),
                "carried_skips": list(self.carried_skips),
            }
            object.__setattr__(self, "digest", _digest(material))
        else:
            object.__setattr__(self, "digest", _text(self.digest, 128))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "delta_id": self.delta_id,
            "parent_mission_id": self.parent_mission_id,
            "mission_id": self.mission_id,
            "added_endpoints": list(self.added_endpoints),
            "removed_endpoints": list(self.removed_endpoints),
            "retested": list(self.retested),
            "carried_skips": list(self.carried_skips),
            "digest": self.digest,
        }

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


def build_mission_plan(
    target: str,
    scan_context: Any = None,
    attack_policy: Any = None,
    scan_policy: Any = None,
    planned_tools: Any = (),
    planned_endpoints: Any = (),
    parent_mission_id: str = "",
    mission_id: str = "",
    created_at: str = "",
) -> MissionPlanV1:
    """Build a snapshot while accepting either IDs or the typed policy objects."""

    context_id = _id_from_policy(scan_context, "context_id", "scan_context_id")
    attack_id = _id_from_policy(attack_policy, "policy_id", "attack_policy_id")
    scan_id = _id_from_policy(scan_policy, "policy_id", "scan_policy_id")
    tools = []
    for value in _values(planned_tools):
        tools.append(_identifier(value, "tool_name", "public_name", "name") or _text(value, 500))
    endpoints = [_endpoint_key(value) for value in _values(planned_endpoints)]
    return MissionPlanV1(
        mission_id=mission_id,
        parent_mission_id=parent_mission_id,
        target=target,
        scan_context_id=context_id,
        attack_policy_id=attack_id,
        scan_policy_id=scan_id,
        planned_tools=tuple(tools),
        planned_endpoints=tuple(item for item in endpoints if item),
        created_at=created_at,
    )


def _plan_data(value: Any) -> Mapping[str, Any]:
    return _mapping(value)


def diff_mission_plan(
    prev: Any,
    curr: Any,
    prev_endpoints: Any = None,
    curr_endpoints: Any = None,
) -> MissionDeltaV1:
    """Compute a delta and mark the intersection for re-audit.

    The endpoint arguments are explicit so a scheduler can diff newly
    discovered surface even when the plan snapshot was created before queue
    normalization.
    """

    previous = _plan_data(prev)
    current = _plan_data(curr)
    old_values = prev_endpoints if prev_endpoints is not None else previous.get("planned_endpoints") or []
    new_values = curr_endpoints if curr_endpoints is not None else current.get("planned_endpoints") or []
    old = {_endpoint_key(value) for value in _values(old_values) if _endpoint_key(value)}
    new = {_endpoint_key(value) for value in _values(new_values) if _endpoint_key(value)}
    added = tuple(sorted(new - old))
    removed = tuple(sorted(old - new))
    # Existing surface is intentionally retested after replanning.  Callers
    # may pass explicit ``retested`` metadata to narrow this set.
    explicit = current.get("retested")
    if explicit is not None:
        retested = tuple(sorted({_endpoint_key(value) for value in _values(explicit) if _endpoint_key(value)} & new))
    else:
        retested = tuple(sorted(old & new))
    carried = []
    for source in (previous, current):
        carried.extend(_values(source.get("carried_skips") or source.get("skipped") or source.get("skip_reasons")))
    return MissionDeltaV1(
        parent_mission_id=_text(previous.get("mission_id") or previous.get("parent_mission_id"), 120),
        mission_id=_text(current.get("mission_id"), 120),
        added_endpoints=added,
        removed_endpoints=removed,
        retested=retested,
        carried_skips=tuple(str(item) for item in carried if str(item).strip()),
    )


def apply_plan_delta(plan: Any, delta: Any) -> MissionPlanV1:
    """Materialize a new child plan from a mission delta.

    Removed endpoints are dropped, added endpoints are appended, and the
    parent mission linkage is preserved.  The resulting snapshot is
    declarative only; it does not dispatch or execute any task.
    """

    previous = _plan_data(plan)
    change = _mapping(delta)
    if isinstance(plan, MissionPlanV1):
        previous = plan.to_dict()
    if isinstance(delta, MissionDeltaV1):
        change = delta.to_dict()
    old = {_endpoint_key(value) for value in _values(previous.get("planned_endpoints") or []) if _endpoint_key(value)}
    removed = {_endpoint_key(value) for value in _values(change.get("removed_endpoints") or []) if _endpoint_key(value)}
    added = {_endpoint_key(value) for value in _values(change.get("added_endpoints") or []) if _endpoint_key(value)}
    endpoints = tuple(sorted((old - removed) | added))
    return MissionPlanV1(
        parent_mission_id=_text(previous.get("mission_id"), 120),
        target=_text(previous.get("target"), 8000),
        scan_context_id=_text(previous.get("scan_context_id"), 120),
        attack_policy_id=_text(previous.get("attack_policy_id"), 120),
        scan_policy_id=_text(previous.get("scan_policy_id"), 120),
        planned_tools=tuple(previous.get("planned_tools") or ()),
        planned_endpoints=endpoints,
    )


__all__ = [
    "MissionPlanV1",
    "MissionDeltaV1",
    "build_mission_plan",
    "diff_mission_plan",
    "apply_plan_delta",
]
