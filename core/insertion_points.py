"""Canonical parameter/insertion-point enumeration for Phase 2C.

The enumerator only constructs request variants.  It never sends them.  This
keeps payload generation and injection location coverage reusable by OOB and
other adapters while the existing guarded transport remains the only I/O
boundary.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Tuple
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit


InsertionLocation = str
VALID_INSERTION_LOCATIONS = {
    "query", "body_form", "body_json", "header", "cookie", "path",
    "graphql_var", "multipart",
}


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


def _text(value: Any, limit: int = 2000) -> str:
    return str(value or "").strip()[:limit]


def _values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return list(value)
    return [value]


def canonical_location(location: Any, method: str = "GET") -> str:
    value = _text(location, 80).lower().replace("-", "_")
    aliases = {
        "form": "body_form",
        "body": "body_json" if _text(method, 20).upper() not in {"GET", "HEAD"} else "query",
        "json": "body_json",
        "graphql": "graphql_var",
        "graphql_variable": "graphql_var",
        "variable": "graphql_var",
        "header_param": "header",
        "headers": "header",
        "cookies": "cookie",
        "url_path": "path",
        "unknown": "query" if _text(method, 20).upper() in {"GET", "HEAD"} else "body_json",
    }
    value = aliases.get(value, value)
    if value not in VALID_INSERTION_LOCATIONS:
        value = "query" if _text(method, 20).upper() in {"GET", "HEAD"} else "body_json"
    return value


def _encoding_for(location: str, supplied: Any = "") -> str:
    value = _text(supplied, 30).lower()
    if value in {"raw", "url", "json_escape"}:
        return value
    if location in {"query", "path"}:
        return "url"
    if location in {"body_json", "graphql_var"}:
        return "json_escape"
    return "raw"


def _unique_strings(value: Any, limit: int = 100) -> tuple[str, ...]:
    result: list[str] = []
    for item in _values(value):
        text = _text(item, 500)
        if text and text not in result:
            result.append(text)
        if len(result) >= limit:
            break
    return tuple(result)


def _endpoint_fields(endpoint: Any) -> tuple[str, str, str]:
    data = _mapping(endpoint)
    if data:
        url = _text(data.get("url") or data.get("endpoint_url") or data.get("target_url"), 8000)
        method = _text(data.get("method") or "GET", 20).upper()
        reference = _text(
            data.get("endpoint_reference_id")
            or data.get("reference_id")
            or data.get("operation_id")
            or data.get("id"),
            500,
        )
        return url, method, reference
    return _text(endpoint, 8000), "GET", ""


def _parameter_rows(parameters: Any, method: str) -> list[dict[str, Any]]:
    data = parameters
    if isinstance(data, Mapping):
        properties = data.get("properties")
        if isinstance(properties, Mapping):
            data = [{"name": name, **dict(_mapping(value))} for name, value in properties.items()]
        else:
            data = [{"name": name, **dict(_mapping(value))} for name, value in data.items()]
    if isinstance(data, str):
        data = [item.strip() for item in data.split(",") if item.strip()]
    if data is None:
        data = []
    result: list[dict[str, Any]] = []
    for row in _values(data):
        if isinstance(row, str):
            name = _text(row, 500)
            if name:
                result.append({"name": name, "location": canonical_location("unknown", method)})
            continue
        item = dict(_mapping(row))
        name = _text(item.get("name") or item.get("parameter") or item.get("parameter_name"), 500)
        if not name:
            continue
        result.append({
            "name": name,
            "location": canonical_location(
                item.get("location") or item.get("parameter_location") or "unknown",
                _text(item.get("method") or method, 20),
            ),
            "encoding": item.get("encoding"),
            "evidence_ids": item.get("evidence_ids") or item.get("evidence_id") or [],
            "source_ids": item.get("source_ids") or item.get("source_id") or [],
        })
    return result


def _capture_rows(captures: Any, method: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for capture in _values(captures):
        data = dict(_mapping(capture))
        if not data:
            continue
        capture_method = _text(data.get("method") or method, 20).upper()
        capture_params = data.get("parameters") or data.get("params") or data.get("inputs")
        for row in _parameter_rows(capture_params, capture_method):
            row["evidence_ids"] = row.get("evidence_ids") or data.get("evidence_ids") or data.get("evidence_id") or []
            row["source_ids"] = row.get("source_ids") or data.get("source_ids") or data.get("source_id") or []
            rows.append(row)
        for name in _values(data.get("query_parameters") or data.get("query_params")):
            rows.extend(_parameter_rows([{"name": name, "location": "query"}], capture_method))
        for name in _values(data.get("header_names") or data.get("headers")):
            if isinstance(name, Mapping):
                name = name.get("name")
            rows.extend(_parameter_rows([{"name": name, "location": "header"}], capture_method))
        for name in _values(data.get("cookie_names") or data.get("cookies")):
            if isinstance(name, Mapping):
                name = name.get("name")
            rows.extend(_parameter_rows([{"name": name, "location": "cookie"}], capture_method))
    return rows


@dataclass(frozen=True)
class InsertionPointV1:
    insertion_id: str = ""
    endpoint_reference_id: str = ""
    endpoint_url: str = ""
    method: str = "GET"
    location: InsertionLocation = "query"
    name: str = ""
    encoding: str = "raw"
    evidence_ids: Tuple[str, ...] = ()
    source_ids: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "endpoint_url", _text(self.endpoint_url, 8000))
        object.__setattr__(self, "method", _text(self.method or "GET", 20).upper())
        location = canonical_location(self.location, self.method)
        object.__setattr__(self, "location", location)
        object.__setattr__(self, "name", _text(self.name, 500))
        object.__setattr__(self, "encoding", _encoding_for(location, self.encoding))
        object.__setattr__(self, "evidence_ids", _unique_strings(self.evidence_ids))
        object.__setattr__(self, "source_ids", _unique_strings(self.source_ids))
        if not self.insertion_id:
            material = {
                "endpoint_reference_id": _text(self.endpoint_reference_id, 500),
                "endpoint_url": self.endpoint_url,
                "method": self.method,
                "location": location,
                "name": self.name,
                "encoding": self.encoding,
                "evidence_ids": list(self.evidence_ids),
                "source_ids": list(self.source_ids),
            }
            digest = hashlib.sha256(
                json.dumps(material, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()[:20]
            object.__setattr__(self, "insertion_id", f"ins_{digest}")
        else:
            object.__setattr__(self, "insertion_id", _text(self.insertion_id, 120))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "insertion_id": self.insertion_id,
            "endpoint_reference_id": self.endpoint_reference_id,
            "endpoint_url": self.endpoint_url,
            "method": self.method,
            "location": self.location,
            "name": self.name,
            "encoding": self.encoding,
            "evidence_ids": list(self.evidence_ids),
            "source_ids": list(self.source_ids),
        }

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


def enumerate_insertion_points(
    endpoint: Any,
    parameters: Any = None,
    captures: Any = None,
) -> list[InsertionPointV1]:
    """Enumerate unique endpoint/parameter/location combinations.

    Parameters from the application contract and observed captures are merged
    as a cartesian set and deduplicated by the canonical insertion identity.
    No parameter value is retained in the resulting point.
    """

    endpoint_url, method, reference = _endpoint_fields(endpoint)
    if not endpoint_url:
        return []
    endpoint_data = _mapping(endpoint)
    rows = _parameter_rows(
        parameters if parameters is not None else endpoint_data.get("parameters"),
        method,
    )
    rows.extend(_capture_rows(captures, method))
    # Query names present in the endpoint URL are real insertion points even
    # when the caller supplied no separate application-contract parameters.
    try:
        parsed = urlsplit(endpoint_url)
        query_names = [name for name, _ in parse_qsl(parsed.query, keep_blank_values=True) if name]
        rows.extend(_parameter_rows([{"name": name, "location": "query"} for name in query_names], method))
    except (TypeError, ValueError):
        pass
    if not rows:
        rows = [{"name": "", "location": "query"}]

    result: list[InsertionPointV1] = []
    seen: set[str] = set()
    for row in rows:
        point = InsertionPointV1(
            endpoint_reference_id=reference,
            endpoint_url=endpoint_url,
            method=method,
            location=row.get("location", "unknown"),
            name=row.get("name", ""),
            encoding=row.get("encoding", ""),
            evidence_ids=_unique_strings(row.get("evidence_ids")),
            source_ids=_unique_strings(row.get("source_ids")),
        )
        if point.insertion_id in seen:
            continue
        seen.add(point.insertion_id)
        result.append(point)
    return result


def build_test_value(point: InsertionPointV1, payload: Any) -> tuple[Any, dict[str, str]]:
    """Build an un-sent request variant for one insertion point.

    The first tuple member is a URL for query/path points and a body object or
    string for body points.  Headers/cookies are returned separately.  Cookie
    values are never logged here; callers must continue to use the guarded
    transport and redaction boundary.
    """

    if not isinstance(point, InsertionPointV1):
        point = InsertionPointV1(**dict(_mapping(point)))
    value = str(payload if payload is not None else "")
    headers: dict[str, str] = {}
    parsed = urlsplit(point.endpoint_url)
    query_pairs = list(parse_qsl(parsed.query, keep_blank_values=True))
    body: Any = None

    if point.location == "query":
        replaced = False
        for index, (name, current) in enumerate(query_pairs):
            if name == point.name:
                query_pairs[index] = (name, value)
                replaced = True
        if not replaced and point.name:
            query_pairs.append((point.name, value))
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", urlencode(query_pairs), "")), headers

    if point.location == "path":
        path = parsed.path or "/"
        placeholder = "{" + point.name + "}"
        if placeholder in path:
            path = path.replace(placeholder, quote(value, safe=""))
        else:
            path = path.rstrip("/") + "/" + quote(value, safe="")
        return urlunsplit((parsed.scheme, parsed.netloc, path, parsed.query, "")), headers

    if point.location == "header":
        headers[point.name] = value
        return point.endpoint_url, headers

    if point.location == "cookie":
        headers["Cookie"] = f"{point.name}={value}"
        return point.endpoint_url, headers

    if point.location == "body_form":
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        return urlencode({point.name: value}), headers

    if point.location == "multipart":
        headers["Content-Type"] = "multipart/form-data"
        return {point.name: value}, headers

    if point.location == "graphql_var":
        headers["Content-Type"] = "application/json"
        body = {"variables": {point.name: payload}}
        return body, headers

    # body_json is intentionally a small object, not a raw interpolated JSON
    # fragment.  This keeps escaping deterministic and lets callers apply the
    # existing request-body contract before sending.
    headers["Content-Type"] = "application/json"
    body = {point.name: payload}
    return body, headers


__all__ = [
    "InsertionLocation",
    "VALID_INSERTION_LOCATIONS",
    "InsertionPointV1",
    "canonical_location",
    "enumerate_insertion_points",
    "build_test_value",
]
