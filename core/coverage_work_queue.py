"""Durable, target-scoped work items for recon-to-analysis handoff.

The autonomous loop used to receive a large recon snapshot but no explicit
obligation to consume the concrete surface it contained.  A model could
therefore keep testing the origin URL, stop after one generic probe, and still
leave the rest of the discovered surface invisible to the scheduler.

This module is deliberately not a vulnerability detector.  It creates and
tracks *coverage work items* from observed endpoints, parameters, pages, and
knowledge-graph coverage rows.  The model remains responsible for choosing a
test strategy and tool; the queue only makes the selected target explicit,
durable, retryable, and auditable.  Finding status and validation remain owned
by the deterministic evidence pipeline.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit


RUNNABLE_STATUSES = {"queued", "requeue", "inconclusive"}
TERMINAL_STATUSES = {"completed", "failed", "blocked", "not_applicable"}
ALL_STATUSES = RUNNABLE_STATUSES | TERMINAL_STATUSES | {"in_progress", "tested"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _text(value: Any, limit: int = 2000) -> str:
    return str(value or "").strip()[:limit]


def _as_dict(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        try:
            dumped = value.model_dump(mode="json")
            return dumped if isinstance(dumped, dict) else {}
        except Exception:
            return {}
    if hasattr(value, "__dict__"):
        return dict(value.__dict__)
    return {}


def _unique(values: Iterable[Any], limit: int = 200) -> List[str]:
    result: List[str] = []
    seen: set[str] = set()
    for value in values:
        item = _text(value, 1000)
        if item and item not in seen:
            seen.add(item)
            result.append(item)
        if len(result) >= limit:
            break
    return result


def _values(value: Any) -> List[Any]:
    """Treat scalar provenance fields as one value, not an iterable of chars."""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return list(value)
    return [value]


_SECRET_METADATA_KEYS = frozenset({
    "authorization", "proxy_authorization", "cookie", "cookies", "headers",
    "set_cookie", "password", "passwd", "secret", "token", "api_key",
    "apikey", "access_token", "refresh_token", "private_key", "body",
    "request_body", "response_body", "raw_request", "raw_response",
    "credential", "credentials", "value", "payload",
})


def _safe_metadata(value: Any, *, depth: int = 0) -> Any:
    """Keep queue provenance typed and redacted.

    Tool producers are allowed to attach protocol/session context, but the
    queue is a model-facing durable boundary.  It must never become a second
    credential or raw-response store.  Unknown scalar labels are retained in
    bounded form; secret-shaped keys and raw transport fields are discarded.
    """
    if depth > 3:
        return "[TRUNCATED]"
    if isinstance(value, Mapping):
        result: Dict[str, Any] = {}
        for raw_key, raw_value in value.items():
            key = _text(raw_key, 100).strip()
            normalized = key.lower().replace("-", "_")
            if not key or normalized in _SECRET_METADATA_KEYS:
                continue
            result[key] = _safe_metadata(raw_value, depth=depth + 1)
        return result
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_safe_metadata(item, depth=depth + 1) for item in list(value)[:50]]
    if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
        return value
    return _text(value, 1000)


def _session_projection(value: Any) -> Dict[str, Any]:
    """Extract only the non-secret session directive fields."""
    data = _as_dict(value)
    allowed = {
        "schema_version", "domain", "session_id", "identity_id",
        "auth_context_id", "action", "cookie_names", "header_names",
        "storage_state_present", "reason",
    }
    return _safe_metadata({key: data.get(key) for key in allowed if key in data})


def _target_origin(target: str) -> Tuple[str, str, int | None]:
    parsed = urlsplit(str(target or "").strip())
    return (
        parsed.hostname.lower().rstrip(".") if parsed.hostname else "",
        parsed.scheme.lower(),
        parsed.port,
    )


def normalize_work_target(value: Any, base_target: str) -> str:
    """Normalize an observed locator without retaining query values.

    Query names are useful for binding a parameter-oriented test, but values
    can contain credentials, tokens, or target-generated IDs.  The queue keeps
    names with blank values and stores the parameter separately.  This also
    makes an action using ``?id=1`` match the observed work item ``?id=2``.
    """
    raw = _text(value, 4000)
    if not raw:
        return ""
    markdown = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", raw)
    if markdown:
        raw = markdown.group(2).strip()
    # Some local instruct models emit an unmatched trailing backslash while
    # copying a JSON URL.  It is not a meaningful URL path here and would
    # split one observed work item into a phantom endpoint.  Strip only that
    # terminal transport artifact; encoded ``%5C`` remains untouched.
    raw = raw.rstrip("\\")
    if raw.startswith(("/", "?")):
        raw = urljoin(base_target, raw)
    try:
        parsed = urlsplit(raw)
        if parsed.scheme.lower() not in {"http", "https"}:
            return ""
        if not parsed.hostname or parsed.username or parsed.password:
            return ""
        base_host, base_scheme, base_port = _target_origin(base_target)
        host = parsed.hostname.lower().rstrip(".")
        if not base_host:
            return ""
        if host != base_host and not host.endswith(f".{base_host}"):
            return ""
        # Keep the target port boundary.  A different port is a different
        # local service even when the hostname is identical.
        if base_port != parsed.port:
            return ""
        path = parsed.path or "/"
        if not path.startswith("/"):
            path = "/" + path
        query_names = []
        for name, _ in parse_qsl(parsed.query, keep_blank_values=True):
            if name and name not in query_names:
                query_names.append(name)
        query = urlencode([(name, "") for name in query_names])
        netloc = host
        if parsed.port is not None:
            netloc = f"{host}:{parsed.port}"
        return urlunsplit((parsed.scheme.lower(), netloc, path, query, ""))
    except (TypeError, ValueError):
        return ""


def _extract_urls(text: Any) -> List[str]:
    value = str(text or "")
    return [item.rstrip(".,;:)]}>'\"\\") for item in re.findall(r"https?://[^\s<>\"']+", value, re.IGNORECASE)]


def _parameter_rows(endpoint: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = endpoint.get("parameters")
    if raw is None:
        raw = endpoint.get("parameter_names") or endpoint.get("inputs") or []
    if isinstance(raw, dict):
        properties = raw.get("properties")
        if isinstance(properties, dict):
            raw = [
                {"name": name, **(_as_dict(value) if isinstance(value, dict) else {})}
                for name, value in properties.items()
            ]
        else:
            raw = [
                {"name": name, **(_as_dict(value) if isinstance(value, dict) else {})}
                for name, value in raw.items()
            ]
    if isinstance(raw, str):
        raw = [item.strip() for item in raw.split(",") if item.strip()]
    if not isinstance(raw, list):
        return []
    result: List[Dict[str, Any]] = []
    for item in raw:
        if isinstance(item, str):
            name = item.strip()
            if name:
                result.append({"name": name, "location": "query"})
            continue
        row = _as_dict(item)
        name = _text(row.get("name") or row.get("parameter") or row.get("parameter_name"), 500)
        if name:
            result.append({
                "name": name,
                "location": _text(row.get("location") or row.get("parameter_location") or "unknown", 50).lower(),
                "required": bool(row.get("required", False)),
                "data_type": _text(row.get("data_type") or row.get("type") or "unknown", 100),
            })
    return result


def _category_hints(*values: Any) -> List[str]:
    text = " ".join(str(value or "") for value in values).lower()
    patterns = (
        ("sql_injection", ("sql", "sqli", "injection")),
        ("xss", ("xss", "cross-site", "cross site")),
        ("csrf", ("csrf", "cross-site request forgery")),
        ("path_traversal", ("path traversal", "directory traversal", "lfi")),
        ("rfi", ("rfi", "remote file inclusion")),
        ("ssrf", ("ssrf", "server-side request")),
        ("xxe", ("xxe", "xml external")),
        ("ssti", ("ssti", "template injection")),
        ("open_redirect", ("open redirect", "redirect")),
        ("cors", ("cors", "cross-origin")),
        ("graphql", ("graphql",)),
        ("websocket", ("websocket", "ws security")),
        ("session_security", ("session", "jwt", "authentication", "password reset", "mfa", "2fa")),
        ("business_logic", ("business logic", "workflow", "state transition", "price tampering")),
        ("command_injection", ("command injection", "cmdi", "os command")),
    )
    return [name for name, needles in patterns if any(needle in text for needle in needles)]


def _priority(url: str, parameter: str, category_hints: List[str], source: str) -> float:
    parsed = urlsplit(url)
    score = 0.45
    if parsed.path not in {"", "/"}:
        score += 0.18
    if parameter:
        score += 0.16
    if category_hints:
        score += 0.08
    if source in {"knowledge_graph", "endpoint", "request_template"}:
        score += 0.05
    return min(1.0, score)


@dataclass
class CoverageWorkItem:
    """One concrete endpoint/parameter unit handed from recon to analysis."""

    work_item_id: str
    fingerprint: str
    target_url: str
    method: str = "GET"
    parameter: str = ""
    parameter_location: str = ""
    category_hints: List[str] = field(default_factory=list)
    source_kinds: List[str] = field(default_factory=list)
    source_ids: List[str] = field(default_factory=list)
    evidence_ids: List[str] = field(default_factory=list)
    endpoint_reference_id: str = ""
    coverage_id: str = ""
    identity_id: str = ""
    auth_context_id: str = ""
    workflow_id: str = ""
    required_prerequisites: List[str] = field(default_factory=list)
    status: str = "queued"
    attempts: int = 0
    max_attempts: int = 3
    priority_score: float = 0.5
    last_attempt_at: str = ""
    last_tested_at: str = ""
    last_status: str = ""
    last_tool_run_id: str = ""
    last_error: str = ""
    candidate_ids: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: Any) -> Optional["CoverageWorkItem"]:
        data = _as_dict(raw)
        if not data.get("work_item_id") or not data.get("target_url"):
            return None
        status = _text(data.get("status") or "queued", 40).lower()
        if status not in ALL_STATUSES:
            status = "queued"
        try:
            max_attempts = max(1, min(20, int(data.get("max_attempts") or 3)))
        except (TypeError, ValueError):
            max_attempts = 3
        try:
            attempts = max(0, int(data.get("attempts") or 0))
        except (TypeError, ValueError):
            attempts = 0
        try:
            priority_score = max(0.0, min(1.0, float(data.get("priority_score") or 0.5)))
        except (TypeError, ValueError):
            priority_score = 0.5
        return cls(
            work_item_id=_text(data.get("work_item_id"), 200),
            fingerprint=_text(data.get("fingerprint"), 128),
            target_url=_text(data.get("target_url"), 4000),
            method=_text(data.get("method") or "GET", 20).upper(),
            parameter=_text(data.get("parameter"), 500),
            parameter_location=_text(data.get("parameter_location"), 80).lower(),
            category_hints=_unique(_values(data.get("category_hints"))),
            source_kinds=_unique(_values(data.get("source_kinds"))),
            source_ids=_unique(_values(data.get("source_ids"))),
            evidence_ids=_unique(_values(data.get("evidence_ids"))),
            endpoint_reference_id=_text(data.get("endpoint_reference_id"), 500),
            coverage_id=_text(data.get("coverage_id"), 500),
            identity_id=_text(data.get("identity_id"), 500),
            auth_context_id=_text(data.get("auth_context_id"), 500),
            workflow_id=_text(data.get("workflow_id"), 500),
            required_prerequisites=_unique(_values(data.get("required_prerequisites"))),
            status=status,
            attempts=attempts,
            max_attempts=max_attempts,
            priority_score=priority_score,
            last_attempt_at=_text(data.get("last_attempt_at"), 100),
            last_tested_at=_text(data.get("last_tested_at"), 100),
            last_status=_text(data.get("last_status"), 80),
            last_tool_run_id=_text(data.get("last_tool_run_id"), 500),
            last_error=_text(data.get("last_error"), 2000),
            candidate_ids=_unique(_values(data.get("candidate_ids"))),
            metadata=_safe_metadata(data.get("metadata") or {}) if isinstance(data.get("metadata"), dict) else {},
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class CoverageWorkQueue:
    """Reconcile discovered surface into a durable, retryable work queue."""

    def __init__(self, target: str = "", items: Iterable[Any] = ()) -> None:
        self.target = _text(target, 4000)
        self._items: Dict[str, CoverageWorkItem] = {}
        self._by_fingerprint: Dict[str, CoverageWorkItem] = {}
        for raw in items:
            item = raw if isinstance(raw, CoverageWorkItem) else CoverageWorkItem.from_dict(raw)
            if item is not None:
                self._items[item.work_item_id] = item
                if item.fingerprint:
                    self._by_fingerprint[item.fingerprint] = item

    @classmethod
    def from_state(cls, target: str, state: Any, snapshot: Any = None) -> "CoverageWorkQueue":
        existing = list(getattr(state, "coverage_work_items", []) or [])
        queue = cls(target, existing)
        endpoint_rows = cls._state_rows(getattr(state, "endpoints", []) or [])
        concrete_endpoint_count = 0

        for endpoint in endpoint_rows:
            url = normalize_work_target(endpoint.get("url") or endpoint.get("target_url"), target)
            if not url:
                continue
            if urlsplit(url).path not in {"", "/"}:
                concrete_endpoint_count += 1
            params = _parameter_rows(endpoint)
            if not params:
                queue.add_observation(
                    url=url,
                    method=endpoint.get("method") or "GET",
                    source_kind="endpoint",
                    source_ids=endpoint.get("source_ids") or endpoint.get("source_id") or [],
                    evidence_ids=endpoint.get("evidence_ids") or [],
                    endpoint_reference_id=endpoint.get("operation_id") or endpoint.get("endpoint_reference_id") or "",
                    category_values=(endpoint.get("category"), endpoint.get("source"), endpoint.get("endpoint_kind")),
                    metadata={"content_type": endpoint.get("content_type") or ""},
                )
            else:
                for parameter in params:
                    queue.add_observation(
                        url=url,
                        method=endpoint.get("method") or parameter.get("method") or "GET",
                        parameter=parameter.get("name") or "",
                        parameter_location=parameter.get("location") or "",
                        source_kind="endpoint",
                        source_ids=endpoint.get("source_ids") or endpoint.get("source_id") or [],
                        evidence_ids=endpoint.get("evidence_ids") or parameter.get("evidence_ids") or [],
                        endpoint_reference_id=endpoint.get("operation_id") or endpoint.get("endpoint_reference_id") or "",
                        category_values=(endpoint.get("category"), endpoint.get("source"), endpoint.get("endpoint_kind"), parameter.get("data_type")),
                        metadata={"required": bool(parameter.get("required", False)), "data_type": parameter.get("data_type") or "unknown"},
                    )

        # ``TargetState.attack_surface`` is a redacted compatibility
        # projection of the knowledge graph. It is still a real recon source
        # and may be the only concrete locator available after a restart when
        # the richer endpoint table was not persisted by an older adapter.
        # Recover endpoint/operation/api/page/form locators here, but do not
        # turn bare parameter nodes into invented endpoints.
        surface = _as_dict(getattr(state, "attack_surface", {}) or {})
        surface_rows = cls._state_rows(surface.get("nodes", []) or [])
        surface_candidates: List[Tuple[Dict[str, Any], str]] = []
        for node in surface_rows:
            kind = _text(
                node.get("kind") or node.get("node_type") or node.get("type"),
                80,
            ).lower()
            if kind not in {"endpoint", "operation", "api", "page", "form", "graphql"}:
                continue
            url = normalize_work_target(
                node.get("url") or node.get("target_url") or node.get("canonical_locator"),
                target,
            )
            if not url:
                continue
            surface_candidates.append((node, url))
            if urlsplit(url).path not in {"", "/"}:
                concrete_endpoint_count += 1
        for node, url in surface_candidates:
            if urlsplit(url).path in {"", "/"} and concrete_endpoint_count:
                continue
            node_kind = _text(
                node.get("kind") or node.get("node_type") or node.get("type"),
                80,
            ).lower()
            queue.add_observation(
                url=url,
                method=node.get("method") or "GET",
                parameter=node.get("parameter_name") or node.get("parameter") or "",
                parameter_location=node.get("parameter_location") or node.get("location") or "",
                source_kind="knowledge_graph_surface",
                source_ids=node.get("source_ids") or node.get("reference_id") or [],
                evidence_ids=node.get("evidence_ids") or [],
                endpoint_reference_id=node.get("reference_id") or node.get("endpoint_reference_id") or "",
                category_values=(node_kind, node.get("protocol"), node.get("risk"), node.get("detail")),
                metadata={
                    "surface_kind": _text(node.get("kind") or node.get("node_type") or node.get("type"), 80),
                    "protocol": _text(node.get("protocol") or "http", 40),
                    "risk": node.get("risk", 0.0),
                },
            )

        for row in cls._state_rows(getattr(state, "coverage", []) or []):
            url = normalize_work_target(
                row.get("target_url") or row.get("endpoint_url") or row.get("url") or row.get("locator") or "",
                target,
            )
            if not url:
                # The graph projection commonly stores only node IDs.  The
                # endpoint table above is the safe locator source; preserve
                # the graph linkage when a matching URL becomes available.
                continue
            queue.add_observation(
                url=url,
                method=row.get("method") or "GET",
                parameter=row.get("parameter") or row.get("parameter_name") or "",
                parameter_location=row.get("parameter_location") or "",
                source_kind="knowledge_graph",
                source_ids=row.get("source_ids") or [],
                evidence_ids=row.get("evidence_ids") or [],
                endpoint_reference_id=row.get("endpoint_reference_id") or row.get("endpoint_node_id") or "",
                coverage_id=row.get("coverage_id") or "",
                identity_id=row.get("identity_id") or "",
                auth_context_id=row.get("auth_context_id") or "",
                workflow_id=row.get("workflow_id") or "",
                required_prerequisites=row.get("required_prerequisites") or [],
                category_values=(row.get("policy_id"), row.get("gap_reason"), row.get("status")),
            )

        # Request templates are a higher-fidelity handoff than free-form
        # observations: they carry the discovered origin/path/method and
        # often a parameter schema. Reconstruct the concrete URL without
        # retaining request values.
        if snapshot is not None:
            for template in cls._state_rows(getattr(snapshot, "request_templates", []) or []):
                origin = _text(template.get("origin") or target, 4000)
                path = _text(template.get("path_template") or template.get("path") or "", 4000)
                locator = (
                    path
                    if path.startswith(("/", "?"))
                    else (
                        origin
                        if not path
                        else f"{origin.rstrip('/')}/{path.lstrip('/')}"
                    )
                )
                url = normalize_work_target(locator, target)
                if not url:
                    continue
                if urlsplit(url).path not in {"", "/"}:
                    concrete_endpoint_count += 1
                parameters = template.get("parameter_schema") or template.get("parameters") or []
                parameter_rows = _parameter_rows({"parameters": parameters})
                if not parameter_rows:
                    parameter_rows = [{"name": "", "location": ""}]
                for parameter in parameter_rows:
                    queue.add_observation(
                        url=url,
                        method=template.get("method") or "GET",
                        parameter=parameter.get("name") or "",
                        parameter_location=parameter.get("location") or "",
                        source_kind="request_template",
                        source_ids=template.get("observation_ids") or template.get("template_id") or [],
                        evidence_ids=template.get("evidence_ids") or [],
                        endpoint_reference_id=template.get("template_id") or "",
                        category_values=(template.get("side_effect_class"), template.get("content_type"), template.get("path_template")),
                        metadata={"template_id": template.get("template_id") or ""},
                    )

        observation_rows = []
        if snapshot is not None:
            observation_rows.extend(cls._state_rows(getattr(snapshot, "observations", []) or []))
            observation_rows.extend(cls._state_rows(getattr(snapshot, "browser_runs", []) or []))
        observation_rows.extend(cls._state_rows(getattr(state, "pages_visited", []) or []))
        observation_rows.extend(cls._state_rows(getattr(state, "interaction_log", []) or []))
        for row in observation_rows:
            direct = row.get("target_url") or row.get("url") or row.get("href") or ""
            serialized = json.dumps(row, ensure_ascii=False, default=str)
            values = [
                direct,
                *_extract_urls(row.get("summary")),
                *_extract_urls(row.get("response_excerpt")),
                *_extract_urls(row.get("content")),
                *_extract_urls(serialized),
            ]
            for value in values:
                url = normalize_work_target(value, target)
                if not url:
                    continue
                parsed = urlsplit(url)
                # The origin itself is useful only when no concrete route was
                # discovered. Avoid allowing repeated home-page observations
                # to crowd out actionable routes.
                if parsed.path in {"", "/"} and concrete_endpoint_count:
                    continue
                queue.add_observation(
                    url=url,
                    method=row.get("method") or "GET",
                    parameter=row.get("parameter") or "",
                    parameter_location=row.get("parameter_location") or "",
                    source_kind="observation",
                    source_ids=[row.get("observation_id") or row.get("page_id") or row.get("event_id") or ""],
                    evidence_ids=row.get("evidence_ids") or [row.get("observation_id") or ""],
                    category_values=(row.get("kind"), row.get("role"), row.get("summary"), value),
                    metadata={"status_code": row.get("status_code") or ""},
                )

        # If the legacy parser has no structured endpoint rows but raw recon
        # still contains observed absolute URLs, recover those as handoff
        # items. Raw text remains a source hint only; it never becomes proof.
        for value in _extract_urls(getattr(state, "raw_recon", "")):
            url = normalize_work_target(value, target)
            if not url:
                continue
            if urlsplit(url).path in {"", "/"} and concrete_endpoint_count:
                continue
            queue.add_observation(
                url=url,
                method="GET",
                source_kind="raw_recon_locator",
                category_values=(value,),
            )
        return queue

    @staticmethod
    def _state_rows(values: Any) -> List[Dict[str, Any]]:
        result: List[Dict[str, Any]] = []
        for value in list(values or []):
            row = _as_dict(value)
            if row:
                result.append(row)
        return result

    def add_observation(
        self,
        *,
        url: str,
        method: str = "GET",
        parameter: str = "",
        parameter_location: str = "",
        source_kind: str = "observation",
        source_ids: Any = None,
        evidence_ids: Any = None,
        endpoint_reference_id: str = "",
        coverage_id: str = "",
        identity_id: str = "",
        auth_context_id: str = "",
        workflow_id: str = "",
        required_prerequisites: Any = None,
        category_values: Any = None,
        metadata: Any = None,
    ) -> Optional[CoverageWorkItem]:
        normalized = normalize_work_target(url, self.target)
        if not normalized:
            return None
        method_value = _text(method or "GET", 20).upper()
        parameter_value = _text(parameter, 500)
        location_value = _text(parameter_location, 80).lower()
        material = {
            "target_url": normalized,
            "method": method_value,
            "parameter": parameter_value,
            "parameter_location": location_value,
            "identity_id": _text(identity_id, 500),
            "auth_context_id": _text(auth_context_id, 500),
            "workflow_id": _text(workflow_id, 500),
        }
        fingerprint = hashlib.sha256(
            json.dumps(material, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()[:48]
        item = self._by_fingerprint.get(fingerprint)
        hints = _category_hints(*_values(category_values))
        if not hints:
            hints = ["unclassified_surface"]
        if item is None:
            item = CoverageWorkItem(
                work_item_id=f"coverage_work_{fingerprint[:24]}",
                fingerprint=fingerprint,
                target_url=normalized,
                method=method_value,
                parameter=parameter_value,
                parameter_location=location_value,
                category_hints=hints,
                source_kinds=_unique([source_kind]),
                source_ids=_unique(_values(source_ids)),
                evidence_ids=_unique(_values(evidence_ids)),
                endpoint_reference_id=_text(endpoint_reference_id, 500),
                coverage_id=_text(coverage_id, 500),
                identity_id=_text(identity_id, 500),
                auth_context_id=_text(auth_context_id, 500),
                workflow_id=_text(workflow_id, 500),
                required_prerequisites=_unique(_values(required_prerequisites)),
                priority_score=_priority(normalized, parameter_value, hints, source_kind),
                metadata=_safe_metadata(metadata or {}) if isinstance(metadata, dict) else {},
            )
            self._items[item.work_item_id] = item
            self._by_fingerprint[fingerprint] = item
            return item

        item.category_hints = _unique([*item.category_hints, *hints])
        item.source_kinds = _unique([*item.source_kinds, source_kind])
        item.source_ids = _unique([*item.source_ids, *_values(source_ids)])
        item.evidence_ids = _unique([*item.evidence_ids, *_values(evidence_ids)])
        item.required_prerequisites = _unique([*item.required_prerequisites, *_values(required_prerequisites)])
        if endpoint_reference_id and not item.endpoint_reference_id:
            item.endpoint_reference_id = _text(endpoint_reference_id, 500)
        if coverage_id and not item.coverage_id:
            item.coverage_id = _text(coverage_id, 500)
        if isinstance(metadata, dict):
            item.metadata = _safe_metadata({**item.metadata, **metadata})
        return item

    def ingest_tool_result(
        self,
        result: Any,
        *,
        source_kind: str = "tool_result",
    ) -> List[CoverageWorkItem]:
        """Ingest a typed producer result into the concrete coverage queue.

        This is intentionally an observation-to-work projection, not a
        finding importer.  Protocol operations, insertion locations, and
        session directives become queue provenance; candidate status is never
        used to mark an item complete or validated.
        """
        data = _as_dict(result)
        result_target = _text(data.get("target"), 4000)
        if not self.target and result_target:
            self.target = result_target
        metrics = data.get("metrics") if isinstance(data.get("metrics"), Mapping) else {}
        tool_name = _text(data.get("tool_name") or source_kind, 200)
        rows: List[Any] = []
        observations = data.get("observations")
        if isinstance(observations, (list, tuple)):
            rows.extend(observations)

        # A protocol producer may have no HTTP observation yet (for example,
        # a parser that discovered an operation from a schema).  Operations
        # are still valid coverage seeds as long as they contain an origin.
        for operation in metrics.get("operations", []) if isinstance(metrics, Mapping) else []:
            if isinstance(operation, Mapping):
                rows.append({
                    "observation_id": operation.get("operation_id") or operation.get("operation_ref"),
                    "target_url": operation.get("origin"),
                    "method": operation.get("method") or "GET",
                    "metadata": operation,
                })

        ingested: List[CoverageWorkItem] = []
        seen: set[str] = set()
        result_session = _session_projection(metrics.get("session")) if isinstance(metrics, Mapping) else {}
        result_protocol = _text(metrics.get("protocol"), 40) if isinstance(metrics, Mapping) else ""
        for raw_observation in rows:
            observation = _as_dict(raw_observation)
            target_url = _text(
                observation.get("target_url") or observation.get("url") or result_target,
                4000,
            )
            if not target_url:
                continue
            metadata = observation.get("metadata") if isinstance(observation.get("metadata"), Mapping) else {}
            session = _session_projection(metadata.get("session") or result_session)
            protocol = _text(metadata.get("protocol") or result_protocol, 40).lower()
            operation_id = _text(
                metadata.get("operation_id") or metadata.get("operation_ref") or "",
                500,
            )
            observation_id = _text(
                observation.get("observation_id") or observation.get("id") or "",
                500,
            )
            location = _text(
                metadata.get("parameter_location")
                or metadata.get("location")
                or observation.get("parameter_location")
                or "",
                80,
            ).lower()
            parameter = _text(
                metadata.get("parameter")
                or metadata.get("parameter_name")
                or observation.get("parameter")
                or "",
                500,
            )
            evidence_ids = metadata.get("evidence_ids") or observation.get("artifact_ids") or []
            if observation_id:
                evidence_ids = [*(_values(evidence_ids)), observation_id]
            safe_metadata = {
                "tool_name": tool_name,
                "observation_kind": _text(observation.get("kind"), 100),
                "protocol": protocol,
                "operation_id": operation_id,
                "operation_ref": _text(metadata.get("operation_ref"), 500),
                "parameter_location": location,
                "session": session,
                "session_action": _text(session.get("action"), 40),
                "coverage_id": _text(metadata.get("coverage_id"), 500),
                "workflow_id": _text(metadata.get("workflow_id"), 500),
                "identity_id": _text(metadata.get("identity_id") or session.get("identity_id"), 500),
                "auth_context_id": _text(metadata.get("auth_context_id") or session.get("auth_context_id"), 500),
                "insertion_id": _text(metadata.get("insertion_id"), 500),
                "correlation_id": _text(metadata.get("correlation_id"), 500),
                "source": source_kind,
            }
            # Preserve explicitly declared protocol metadata, but never copy
            # request/response/body/header values into the durable queue.
            safe_metadata.update({
                key: metadata[key]
                for key in (
                    "parser_context", "side_effect_class", "endpoint_reference_id",
                    "source_id", "source_ids", "coverage_status", "oob_status",
                    "oob_attributed", "oob_stale", "cleanup_verified", "reproduced",
                )
                if key in metadata
            })
            item = self.add_observation(
                url=target_url,
                method=observation.get("method") or "GET",
                parameter=parameter,
                parameter_location=location,
                source_kind=source_kind,
                source_ids=metadata.get("source_ids") or metadata.get("source_id") or observation_id,
                evidence_ids=evidence_ids,
                endpoint_reference_id=(
                    metadata.get("endpoint_reference_id")
                    or operation_id
                ),
                coverage_id=metadata.get("coverage_id") or "",
                identity_id=metadata.get("identity_id") or session.get("identity_id") or "",
                auth_context_id=metadata.get("auth_context_id") or session.get("auth_context_id") or "",
                workflow_id=metadata.get("workflow_id") or "",
                required_prerequisites=(
                    ["identity_context"]
                    if session.get("action") in {"attach", "block_expired", "require_refresh"}
                    else []
                ),
                category_values=(
                    tool_name,
                    observation.get("kind"),
                    protocol,
                    metadata.get("category"),
                ),
                metadata=safe_metadata,
            )
            if item is not None and item.work_item_id not in seen:
                seen.add(item.work_item_id)
                ingested.append(item)
        return ingested

    # Compatibility aliases keep producer integrations readable without
    # forcing existing callers to change their queue API.
    add_tool_result = ingest_tool_result
    ingest_result = ingest_tool_result

    def record_tool_result(
        self,
        work_item_id: str,
        result: Any,
        *,
        retryable: Optional[bool] = None,
    ) -> Optional[CoverageWorkItem]:
        """Reconcile one typed tool result with a claimed work item."""
        data = _as_dict(result)
        status = _text(data.get("status") or "failed", 40).lower()
        if status == "success":
            status = "succeeded"
        errors = data.get("errors") if isinstance(data.get("errors"), list) else []
        error_text = "; ".join(
            _text(_as_dict(item).get("message") or _as_dict(item).get("code"), 400)
            for item in errors
            if _as_dict(item)
        )
        observations = data.get("observations") if isinstance(data.get("observations"), list) else []
        evidence_ids = [
            _as_dict(item).get("observation_id")
            for item in observations
            if _as_dict(item).get("observation_id")
        ]
        candidates = data.get("candidate_findings") if isinstance(data.get("candidate_findings"), list) else []
        candidate_ids = [
            _as_dict(item).get("candidate_id")
            for item in candidates
            if _as_dict(item).get("candidate_id")
        ]
        if retryable is None:
            retryable = any(bool(_as_dict(item).get("retryable")) for item in errors)
        self.record_outcome(
            work_item_id,
            status=status,
            tool_run_id=_text(data.get("tool_run_id"), 500),
            error=error_text,
            evidence_ids=evidence_ids,
            candidate_ids=candidate_ids,
            retryable=bool(retryable),
        )
        item = self._item_by_id(work_item_id)
        if item is not None:
            metrics = data.get("metrics") if isinstance(data.get("metrics"), Mapping) else {}
            item.metadata = _safe_metadata({
                **item.metadata,
                "last_result_status": status,
                "last_result_protocol": metrics.get("protocol", ""),
                "last_result_session_action": _session_projection(metrics.get("session")).get("action", ""),
            })
        return item

    def claim_next(self) -> Tuple[Optional[CoverageWorkItem], str]:
        """Claim the highest-priority runnable item for a live producer."""
        for item in self.runnable_items():
            session = _session_projection(item.metadata.get("session"))
            requires_identity = any(
                str(value).lower() in {"identity_context", "authenticated_session", "auth_context"}
                for value in item.required_prerequisites
            )
            if requires_identity and session.get("action") == "block_expired":
                self.mark_blocked(item.work_item_id, "coverage work item blocked: session expired")
                continue
            if requires_identity and session.get("action") == "require_refresh":
                self.mark_blocked(item.work_item_id, "coverage work item blocked: session refresh required")
                continue
            self.start(item.work_item_id)
            return item, ""
        return None, ""

    def next_runnable(self) -> Tuple[Optional[CoverageWorkItem], str]:
        return self.claim_next()

    def delta(self, previous: Any) -> Dict[str, Any]:
        """Return a bounded, redacted queue delta for re-audit scheduling."""
        if isinstance(previous, CoverageWorkQueue):
            previous_rows = previous.to_dicts()
        elif isinstance(previous, Mapping):
            previous_rows = previous.get("items") or previous.get("coverage_work_items") or []
        else:
            previous_rows = previous or []
        before = {
            _text(_as_dict(row).get("work_item_id") or _as_dict(row).get("fingerprint"), 200): _as_dict(row)
            for row in previous_rows
            if _as_dict(row).get("work_item_id") or _as_dict(row).get("fingerprint")
        }
        after = {item.work_item_id: item.to_dict() for item in self.items()}
        added = [_safe_metadata(after[key]) for key in sorted(set(after) - set(before))]
        removed = [_safe_metadata(before[key]) for key in sorted(set(before) - set(after))]
        changed = [
            _safe_metadata({"before": before[key], "after": after[key]})
            for key in sorted(set(after) & set(before))
            if _safe_metadata(before[key]) != _safe_metadata(after[key])
        ]
        digest = hashlib.sha256(
            json.dumps({"added": added, "removed": removed, "changed": changed}, sort_keys=True, default=str).encode()
        ).hexdigest()[:32]
        return {
            "schema_version": "1.0",
            "added": added[:250],
            "removed": removed[:250],
            "changed": changed[:250],
            "added_count": len(added),
            "removed_count": len(removed),
            "changed_count": len(changed),
            "digest": digest,
        }

    def live_delta(self, previous: Any) -> Dict[str, Any]:
        return self.delta(previous)

    def items(self) -> List[CoverageWorkItem]:
        return sorted(
            self._items.values(),
            key=lambda item: (-item.priority_score, item.work_item_id),
        )

    def runnable_items(self) -> List[CoverageWorkItem]:
        return [item for item in self.items() if item.status in RUNNABLE_STATUSES]

    def has_runnable(self) -> bool:
        return bool(self.runnable_items())

    def summary(self) -> Dict[str, Any]:
        counts: Dict[str, int] = {status: 0 for status in sorted(ALL_STATUSES)}
        for item in self._items.values():
            counts[item.status] = counts.get(item.status, 0) + 1
        runnable = sum(counts.get(status, 0) for status in RUNNABLE_STATUSES)
        in_progress = counts.get("in_progress", 0)
        # ``inconclusive`` is already part of RUNNABLE_STATUSES.  Counting it
        # a second time inflated the unresolved denominator and made a queue
        # projection disagree with its own per-status counts.
        unresolved = runnable + in_progress + counts.get("failed", 0) + counts.get("blocked", 0)
        unaccounted = runnable + in_progress
        return {
            "total": len(self._items),
            "runnable": runnable,
            "in_progress": in_progress,
            "completed": counts.get("completed", 0) + counts.get("tested", 0),
            "failed": counts.get("failed", 0),
            "blocked": counts.get("blocked", 0),
            "inconclusive": counts.get("inconclusive", 0),
            "unresolved": unresolved,
            "unaccounted": unaccounted,
            "accounted": max(0, len(self._items) - unaccounted),
            "coverage_complete": bool(self._items) and unresolved == 0,
            "counts": counts,
        }

    def prompt_context(self, *, limit: int = 80) -> Dict[str, Any]:
        limit = max(1, min(250, int(limit)))
        pending = self.runnable_items()
        # Include a small diagnostic tail so the model can avoid repeating a
        # recently blocked item, while keeping the active target list useful.
        diagnostics = [item for item in self.items() if item.status in {"blocked", "failed", "in_progress"}]
        selected: List[CoverageWorkItem] = []
        seen: set[str] = set()
        for item in [*pending, *diagnostics]:
            if item.work_item_id in seen:
                continue
            seen.add(item.work_item_id)
            selected.append(item)
            if len(selected) >= limit:
                break
        return {
            "summary": self.summary(),
            "items": [
                {
                    "work_item_id": item.work_item_id,
                    "target_url": item.target_url,
                    "method": item.method,
                    "parameter": item.parameter,
                    "parameter_location": item.parameter_location,
                    "category_hints": item.category_hints,
                    "status": item.status,
                    "attempts": item.attempts,
                    "max_attempts": item.max_attempts,
                    "priority_score": item.priority_score,
                    "source_kinds": item.source_kinds,
                    "source_ids": item.source_ids,
                    "evidence_ids": item.evidence_ids,
                    "endpoint_reference_id": item.endpoint_reference_id,
                    "coverage_id": item.coverage_id,
                    "identity_id": item.identity_id,
                    "auth_context_id": item.auth_context_id,
                    "workflow_id": item.workflow_id,
                    "required_prerequisites": item.required_prerequisites,
                    "metadata": _safe_metadata(item.metadata),
                    "last_status": item.last_status,
                    "last_error": item.last_error,
                }
                for item in selected
            ],
            "action_binding": {
                "required_when_runnable": True,
                # The provider must emit an observed locator. The controller
                # resolves it to this private ID after the response, so a
                # model cannot accidentally invent scheduler state.
                "field": "endpoint_ref",
                "resolved_id_field": "input_bindings.coverage_work_item_id",
                "endpoint_ref_must_match": True,
                "do_not_mark_finding": True,
            },
        }

    def _item_by_id(self, work_item_id: str) -> Optional[CoverageWorkItem]:
        return self._items.get(_text(work_item_id, 200))

    @staticmethod
    def _action_value(action: Any, name: str, default: Any = "") -> Any:
        if isinstance(action, dict):
            return action.get(name, default)
        return getattr(action, name, default)

    def resolve_action(
        self,
        action: Any,
        *,
        allow_statuses: Optional[Iterable[str]] = None,
    ) -> Tuple[Optional[CoverageWorkItem], str]:
        """Resolve a model/action proposal to one runnable work item."""
        allowed_statuses = set(allow_statuses or RUNNABLE_STATUSES)
        bindings = self._action_value(action, "input_bindings", {}) or {}
        metadata = self._action_value(action, "metadata", {}) or {}
        if not isinstance(bindings, dict):
            bindings = {}
        if not isinstance(metadata, dict):
            metadata = {}
        explicit_id = (
            bindings.get("coverage_work_item_id")
            or bindings.get("_coverage_work_item_id")
            or metadata.get("coverage_work_item_id")
        )
        if explicit_id:
            item = self._item_by_id(str(explicit_id))
            if item is None:
                return None, "coverage_work_item_id is not present in the session queue"
            if item.status not in allowed_statuses:
                return item, f"coverage work item is not runnable: {item.status}"
            session = _session_projection(item.metadata.get("session"))
            requires_identity = any(
                str(value).lower() in {"identity_context", "authenticated_session", "auth_context"}
                for value in item.required_prerequisites
            )
            if requires_identity and session.get("action") == "block_expired":
                return item, "coverage work item blocked: session expired"
            if requires_identity and session.get("action") == "require_refresh":
                return item, "coverage work item blocked: session refresh required"
            endpoint = (
                self._action_value(action, "endpoint_ref", "")
                or self._action_value(action, "target_url", "")
                or bindings.get("target_url")
                or bindings.get("url")
            )
            if endpoint:
                normalized = normalize_work_target(endpoint, self.target)
                if normalized and normalized != item.target_url:
                    return None, "action endpoint does not match its coverage_work_item_id"
            return item, ""

        if not self.has_runnable():
            return None, ""
        endpoint = (
            self._action_value(action, "endpoint_ref", "")
            or self._action_value(action, "target_url", "")
            or bindings.get("target_url")
            or bindings.get("url")
        )
        normalized = normalize_work_target(endpoint, self.target) if endpoint else ""
        method = _text(
            self._action_value(action, "method", "")
            or bindings.get("method")
            or "GET",
            20,
        ).upper()
        parameter = _text(
            self._action_value(action, "parameter", "")
            or bindings.get("parameter")
            or bindings.get("param")
            or "",
            500,
        )
        candidates = [
            item for item in self.items()
            if item.status in allowed_statuses
            if normalized
            and item.target_url == normalized
            and item.method == method
            # An endpoint discovered without a parsed parameter schema is
            # still a valid handoff target for an AI-selected parameter. Do
            # not confuse "parameter unknown" with "wrong parameter"; once
            # recon did record a name, require an exact match.
            and (not parameter or not item.parameter or item.parameter == parameter)
        ]
        if candidates:
            # A model may omit a parameter for an endpoint that has several
            # inputs. Pick the highest-priority concrete item but record the
            # selected ID so the dispatch is still auditable and repeatable.
            item = candidates[0]
            session = _session_projection(item.metadata.get("session"))
            requires_identity = any(
                str(value).lower() in {"identity_context", "authenticated_session", "auth_context"}
                for value in item.required_prerequisites
            )
            if requires_identity and session.get("action") == "block_expired":
                return item, "coverage work item blocked: session expired"
            if requires_identity and session.get("action") == "require_refresh":
                return item, "coverage work item blocked: session refresh required"
            return item, ""
        examples = [item.work_item_id for item in self.runnable_items()[:8]]
        if not normalized:
            return None, "coverage_work_item_required: action must name an observed endpoint_ref and work item"
        return None, (
            "coverage_work_item_required: endpoint does not match a runnable observed work item; "
            f"choose one of {examples}"
        )

    def annotate_action(self, action: Any, item: CoverageWorkItem) -> Any:
        """Attach the resolved ID without exposing it to tool call kwargs."""
        bindings = dict(self._action_value(action, "input_bindings", {}) or {})
        bindings["_coverage_work_item_id"] = item.work_item_id
        try:
            return action.model_copy(update={"input_bindings": bindings})
        except Exception:
            if isinstance(action, dict):
                result = dict(action)
                result["input_bindings"] = bindings
                return result
            return action

    def start(self, work_item_id: str) -> None:
        item = self._item_by_id(work_item_id)
        if item is None:
            return
        item.status = "in_progress"
        item.attempts += 1
        item.last_attempt_at = _now()
        item.last_error = ""

    def record_outcome(
        self,
        work_item_id: str,
        *,
        status: str,
        tool_run_id: str = "",
        error: str = "",
        evidence_ids: Any = None,
        candidate_ids: Any = None,
        retryable: bool = False,
    ) -> None:
        item = self._item_by_id(work_item_id)
        if item is None:
            return
        normalized = _text(status or "failed", 40).lower()
        item.last_status = normalized
        item.last_tool_run_id = _text(tool_run_id, 500)
        item.last_tested_at = _now()
        item.last_error = _text(error, 2000)
        item.evidence_ids = _unique([*item.evidence_ids, *_values(evidence_ids)])
        item.candidate_ids = _unique([*item.candidate_ids, *_values(candidate_ids)])
        if normalized == "succeeded":
            item.status = "completed"
        elif normalized in {"failed", "partial", "cancelled"}:
            item.status = "requeue" if retryable and item.attempts < item.max_attempts else "failed"
        elif normalized in {"blocked", "rejected"}:
            item.status = "blocked"
        else:
            item.status = "inconclusive"

    def record_dispatch_rejection(
        self,
        work_item_id: str,
        *,
        reason: str,
        classification: str,
        action_signature: str = "",
    ) -> None:
        """Record a pre-dispatch rejection without claiming execution.

        Admission, precondition, and input-binding checks happen before a
        tool-run exists.  Treating those checks as a successful queue outcome
        would hide coverage debt; turning the item permanently terminal would
        prevent a later evidence/state change from making it runnable.  Keep
        the item in its current queue status and retain a bounded diagnostic
        ledger instead.
        """
        item = self._item_by_id(work_item_id)
        if item is None:
            return
        metadata = dict(item.metadata or {})
        rows = list(metadata.get("dispatch_rejections") or [])
        rows.append({
            "classification": _text(classification, 120),
            "reason": _text(reason, 2000),
            "action_signature": _text(action_signature, 128),
            "recorded_at": _now(),
        })
        metadata["dispatch_rejections"] = rows[-20:]
        metadata["dispatch_rejection_count"] = len(rows)
        item.metadata = metadata
        item.last_status = "blocked"
        item.last_error = _text(reason, 2000)

    def mark_blocked(self, work_item_id: str, reason: str) -> None:
        item = self._item_by_id(work_item_id)
        if item is None:
            return
        item.status = "blocked"
        item.last_status = "blocked"
        item.last_tested_at = _now()
        item.last_error = _text(reason, 2000)

    def to_dicts(self) -> List[Dict[str, Any]]:
        return [item.to_dict() for item in self.items()]
