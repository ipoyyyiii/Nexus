"""Browser/AJAX frontier records for Phase 2C.

This module turns already-captured browser observations into ranked frontier
items.  It does not open a browser, click a page, or send an HTTP request.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Tuple
from urllib.parse import urlsplit


AjaxTrigger = str
VALID_AJAX_TRIGGERS = {"link", "click", "xhr", "form", "scroll", "websocket", "sse"}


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


def _text(value: Any, limit: int = 4000) -> str:
    return str(value or "").strip()[:limit]


def _values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return list(value)
    return [value]


def _method(value: Any) -> str:
    return _text(value or "GET", 20).upper()


def _trigger(value: Any) -> str:
    candidate = _text(value or "link", 40).lower()
    return candidate if candidate in VALID_AJAX_TRIGGERS else "link"


def _snapshot_value(snapshot: Any, *keys: str) -> Any:
    data = _mapping(snapshot)
    for key in keys:
        if key in data:
            return data[key]
    return []


@dataclass(frozen=True)
class AjaxEventV1:
    event_id: str = ""
    url: str = ""
    trigger: AjaxTrigger = "link"
    depth: int = 0
    parent_url: str = ""
    method: str = "GET"
    resource_type: str = "document"

    def __post_init__(self) -> None:
        object.__setattr__(self, "url", _text(self.url, 8000))
        object.__setattr__(self, "trigger", _trigger(self.trigger))
        try:
            depth = max(0, min(100, int(self.depth)))
        except (TypeError, ValueError):
            depth = 0
        object.__setattr__(self, "depth", depth)
        object.__setattr__(self, "parent_url", _text(self.parent_url, 8000))
        object.__setattr__(self, "method", _method(self.method))
        object.__setattr__(self, "resource_type", _text(self.resource_type or "document", 100).lower())
        if not self.event_id:
            object.__setattr__(self, "event_id", f"ajax_{ajax_event_fingerprint(self)[:20]}")
        else:
            object.__setattr__(self, "event_id", _text(self.event_id, 120))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "event_id": self.event_id,
            "url": self.url,
            "trigger": self.trigger,
            "depth": self.depth,
            "parent_url": self.parent_url,
            "method": self.method,
            "resource_type": self.resource_type,
        }

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


def _event_from_row(row: Any, *, parent_url: str, depth: int, trigger: str, default_resource: str = "document") -> Optional[AjaxEventV1]:
    data = dict(_mapping(row))
    if isinstance(row, str):
        data = {"url": row}
    url = _text(data.get("url") or data.get("href") or data.get("endpoint") or data.get("action"), 8000)
    if not url:
        # Clicks with no navigational URL remain useful as interaction events;
        # the parent page is their concrete browser target.
        if trigger == "click" and parent_url:
            url = parent_url
        else:
            return None
    resource = _text(data.get("resource_type") or data.get("type") or default_resource, 100).lower()
    return AjaxEventV1(
        url=url,
        trigger=trigger,
        depth=depth,
        parent_url=_text(data.get("parent_url") or parent_url, 8000),
        method=_method(data.get("method") or "GET"),
        resource_type=resource,
    )


def plan_ajax_events(
    snapshot: Any,
    xhr_captures: Any,
    depth: int,
    max_events: int = 20,
) -> list[AjaxEventV1]:
    """Build a deduplicated frontier from links, forms, clicks, and XHRs."""

    try:
        event_limit = max(0, min(1000, int(max_events)))
    except (TypeError, ValueError):
        event_limit = 20
    try:
        event_depth = max(0, min(100, int(depth)))
    except (TypeError, ValueError):
        event_depth = 0
    parent_url = _text(_snapshot_value(snapshot, "url", "parent_url"), 8000)
    rows: list[AjaxEventV1] = []

    for item in _values(_snapshot_value(snapshot, "links", "hrefs")):
        event = _event_from_row(item, parent_url=parent_url, depth=event_depth + 1, trigger="link")
        if event:
            rows.append(event)
    for item in _values(_snapshot_value(snapshot, "buttons", "click_targets")):
        event = _event_from_row(item, parent_url=parent_url, depth=event_depth + 1, trigger="click", default_resource="document")
        if event:
            rows.append(event)
    for item in _values(_snapshot_value(snapshot, "forms", "form_actions")):
        event = _event_from_row(item, parent_url=parent_url, depth=event_depth + 1, trigger="form")
        if event:
            rows.append(event)
    captures = xhr_captures if xhr_captures is not None else _snapshot_value(snapshot, "xhr", "xhr_captures", "requests")
    for item in _values(captures):
        data = _mapping(item)
        resource = _text(data.get("resource_type") or data.get("type") or "xhr", 100).lower()
        trigger = "websocket" if resource in {"websocket", "ws"} else "sse" if resource in {"eventsource", "sse"} else "xhr"
        event = _event_from_row(item, parent_url=parent_url, depth=event_depth + 1, trigger=trigger, default_resource=resource)
        if event:
            rows.append(event)

    deduped: dict[str, AjaxEventV1] = {}
    for event in rows:
        deduped.setdefault(ajax_event_fingerprint(event), event)
    return rank_ajax_events(list(deduped.values()))[:event_limit]


def ajax_event_fingerprint(event: Any) -> str:
    data = _mapping(event)
    if not data and isinstance(event, AjaxEventV1):
        data = event.to_dict()
    material = {
        "url": _text(data.get("url"), 8000),
        "trigger": _trigger(data.get("trigger")),
        "parent_url": _text(data.get("parent_url"), 8000),
        "method": _method(data.get("method")),
        "resource_type": _text(data.get("resource_type"), 100).lower(),
    }
    return hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def ajax_event_priority(event: Any) -> float:
    data = _mapping(event)
    url = _text(data.get("url"), 8000).lower()
    trigger = _trigger(data.get("trigger"))
    score = 0.35
    try:
        parsed = urlsplit(url)
        if parsed.path not in {"", "/"}:
            score += 0.15
        if parsed.query:
            score += 0.15
    except ValueError:
        pass
    if any(marker in url for marker in ("/api/", "/graphql", "/v1/", "/v2/", "query", "search", "redirect")):
        score += 0.22
    if trigger in {"xhr", "websocket", "sse", "form"}:
        score += 0.08
    if trigger == "click":
        score += 0.03
    return min(1.0, score)


def rank_ajax_events(events: Iterable[Any]) -> list[AjaxEventV1]:
    """Rank API/GraphQL/query events before ordinary BFS links."""

    normalized: list[AjaxEventV1] = []
    seen: set[str] = set()
    for item in events:
        event = item if isinstance(item, AjaxEventV1) else AjaxEventV1(**dict(_mapping(item)))
        fingerprint = ajax_event_fingerprint(event)
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        normalized.append(event)
    return sorted(
        normalized,
        key=lambda event: (-ajax_event_priority(event), event.depth, event.event_id),
    )


__all__ = [
    "AjaxEventV1",
    "VALID_AJAX_TRIGGERS",
    "plan_ajax_events",
    "ajax_event_fingerprint",
    "ajax_event_priority",
    "rank_ajax_events",
]
