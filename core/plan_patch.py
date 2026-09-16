"""Validated, bounded plan-delta operations for AI replanning.

The model may suggest changes to a plan, but this module only validates a
typed patch.  Applying the patch is deterministic and never executes a tool.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Literal, Mapping


PatchOperation = Literal["add", "remove", "modify", "reorder"]


def _text(value: Any, limit: int = 500) -> str:
    return str(value or "").strip()[:limit]


@dataclass(frozen=True)
class PlanPatchOpV1:
    op: PatchOperation
    action_id: str
    payload: dict[str, Any] = field(default_factory=dict)
    position: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "op": self.op,
            "action_id": self.action_id,
            "payload": dict(self.payload),
            "position": self.position,
        }


@dataclass(frozen=True)
class PlanPatchV1:
    cycle_id: str
    ops: tuple[PlanPatchOpV1, ...] = ()
    schema_version: str = "1.0"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "cycle_id": self.cycle_id,
            "ops": [item.to_dict() for item in self.ops],
        }


def _op(value: Any) -> PlanPatchOpV1:
    if isinstance(value, PlanPatchOpV1):
        return value
    if not isinstance(value, Mapping):
        raise ValueError("plan_patch_operation_not_object")
    operation = _text(value.get("op") or value.get("operation"), 20).lower()
    if operation not in {"add", "remove", "modify", "reorder"}:
        raise ValueError("plan_patch_operation_invalid")
    action_id = _text(value.get("action_id") or value.get("id"), 160)
    if not action_id:
        raise ValueError("plan_patch_action_id_missing")
    payload = value.get("payload")
    if payload is None:
        payload = value.get("action")
    if not isinstance(payload, Mapping):
        payload = {}
    position = value.get("position")
    if position is not None:
        try:
            position = int(position)
        except (TypeError, ValueError) as exc:
            raise ValueError("plan_patch_position_invalid") from exc
    return PlanPatchOpV1(operation, action_id, dict(payload), position)


def validate_plan_patch(
    patch: Any,
    existing_action_ids: Iterable[str] = (),
    *,
    max_ops: int = 16,
) -> PlanPatchV1:
    """Validate a model patch against the currently admitted action IDs."""

    if isinstance(patch, PlanPatchV1):
        value = patch
    else:
        if not isinstance(patch, Mapping):
            raise ValueError("plan_patch_not_object")
        raw_ops = patch.get("ops") or patch.get("operations") or []
        if not isinstance(raw_ops, (list, tuple)):
            raise ValueError("plan_patch_ops_not_array")
        value = PlanPatchV1(
            cycle_id=_text(patch.get("cycle_id") or patch.get("cycle") or "", 160),
            ops=tuple(_op(item) for item in raw_ops),
        )
    if not value.cycle_id:
        raise ValueError("plan_patch_cycle_id_missing")
    if len(value.ops) > max(1, int(max_ops)):
        raise ValueError("plan_patch_too_many_operations")
    existing = {_text(item, 160) for item in existing_action_ids if _text(item, 160)}
    for item in value.ops:
        if item.op in {"remove", "modify", "reorder"} and item.action_id not in existing:
            raise ValueError("plan_patch_action_not_found")
        if item.op == "add":
            tool = _text(item.payload.get("tool_name") or item.payload.get("recommended_tool"), 300)
            hypothesis = _text(item.payload.get("hypothesis_id"), 160)
            if not tool or not hypothesis:
                raise ValueError("plan_patch_add_requires_tool_and_hypothesis")
        if item.op == "reorder" and (item.position is None or item.position < 0 or item.position >= max(1, len(existing))):
            raise ValueError("plan_patch_reorder_position_invalid")
    return value


def apply_plan_patch(proposals: list[Any], patch: PlanPatchV1) -> list[Any]:
    """Apply a validated patch to proposal objects/dicts without dispatch."""

    result = list(proposals)

    def action_id(item: Any) -> str:
        if isinstance(item, Mapping):
            return _text(item.get("action_id"), 160)
        return _text(getattr(item, "action_id", ""), 160)

    for operation in patch.ops:
        index = next((i for i, item in enumerate(result) if action_id(item) == operation.action_id), None)
        if operation.op == "add":
            payload = dict(operation.payload)
            # An add operation is allowed to use a convenient ``id`` alias
            # during validation, but the runtime contract is canonical.  Do
            # not create an unaddressable proposal that cannot be traced or
            # removed by a later patch.
            payload.setdefault("action_id", operation.action_id)
            result.append(payload)
            continue
        if index is None:
            continue
        if operation.op == "remove":
            result.pop(index)
        elif operation.op == "modify":
            current = result[index]
            if isinstance(current, Mapping):
                merged = dict(current)
                merged.update(operation.payload)
                result[index] = merged
            else:
                result[index] = current.model_copy(update=operation.payload) if hasattr(current, "model_copy") else current
        elif operation.op == "reorder":
            item = result.pop(index)
            result.insert(min(int(operation.position or 0), len(result)), item)
    return result


__all__ = ["PlanPatchOpV1", "PlanPatchV1", "apply_plan_patch", "validate_plan_patch"]
