"""Typed, observation-only passive response rules for Phase 2C."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping, Optional, Tuple
from urllib.parse import parse_qsl, urlsplit

from core.redact import redact


PASSIVE_RULES: dict[str, dict[str, Any]] = {
    "missing-csp": {"severity": "medium", "kind": "header"},
    "missing-hsts": {"severity": "medium", "kind": "header"},
    "missing-xfo": {"severity": "low", "kind": "header"},
    "cookie-httponly": {"severity": "medium", "kind": "cookie"},
    "cookie-secure": {"severity": "medium", "kind": "cookie"},
    "cookie-samesite": {"severity": "low", "kind": "cookie"},
    "sensitive-query-param": {"severity": "medium", "kind": "url"},
    "server-banner": {"severity": "info", "kind": "header"},
    "cache-control-missing": {"severity": "low", "kind": "header"},
    "cors-wildcard": {"severity": "medium", "kind": "header"},
}

_SENSITIVE_QUERY_NAMES = {
    "token", "access_token", "refresh_token", "api_key", "apikey", "key",
    "secret", "password", "passwd", "auth", "authorization", "session",
    "code", "otp", "reset_token", "signature",
}


def _text(value: Any, limit: int = 2000) -> str:
    return str(value or "").strip()[:limit]


def _headers(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        return {}
    return {str(key).lower().strip(): item for key, item in value.items()}


def _header_value(headers: Mapping[str, Any], name: str) -> str:
    value = headers.get(name.lower())
    if isinstance(value, (list, tuple)):
        return ", ".join(_text(item, 2000) for item in value)
    return _text(value, 4000)


def _header_values(headers: Mapping[str, Any], name: str) -> list[str]:
    value = headers.get(name.lower())
    if isinstance(value, (list, tuple)):
        return [_text(item, 4000) for item in value if _text(item, 4000)]
    text = _text(value, 4000)
    return [text] if text else []


def _cookie_rows(headers: Mapping[str, Any], metadata: Mapping[str, Any]) -> list[dict[str, Any]]:
    values = _header_values(headers, "set-cookie")
    if not values:
        values = [_text(item, 4000) for item in (metadata.get("set_cookie") or [])]
    result: list[dict[str, Any]] = []
    for raw in values:
        first = raw.split(";", 1)[0].strip()
        if "=" not in first:
            continue
        name = first.split("=", 1)[0].strip()
        if not name:
            continue
        attributes = {item.strip().lower().split("=", 1)[0] for item in raw.split(";")[1:] if item.strip()}
        result.append({"name": name, "attributes": attributes})
    return result


def _finding(
    rule_id: str,
    url: str,
    evidence: Mapping[str, Any],
    observation_id: str,
    source_id: str,
) -> "PassiveFindingV1":
    rule = PASSIVE_RULES[rule_id]
    return PassiveFindingV1(
        rule_id=rule_id,
        severity=str(rule["severity"]),
        url=_text(url, 8000),
        evidence=dict(redact(dict(evidence))),
        observation_id=_text(observation_id, 500),
        source_id=_text(source_id, 500),
    )


@dataclass(frozen=True)
class PassiveFindingV1:
    rule_id: str
    severity: str
    url: str
    evidence: Mapping[str, Any] = field(default_factory=dict)
    observation_id: str = ""
    source_id: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "rule_id", _text(self.rule_id, 100))
        object.__setattr__(self, "severity", _text(self.severity, 40).lower())
        object.__setattr__(self, "url", _text(self.url, 8000))
        object.__setattr__(self, "evidence", redact(dict(self.evidence or {})))
        object.__setattr__(self, "observation_id", _text(self.observation_id, 500))
        object.__setattr__(self, "source_id", _text(self.source_id, 500))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "rule_id": self.rule_id,
            "severity": self.severity,
            "url": self.url,
            "evidence": dict(self.evidence),
            "observation_id": self.observation_id,
            "source_id": self.source_id,
            "status": "observed",
        }

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


def run_passive_rules(
    url: str,
    headers: Mapping[str, Any],
    metadata: Optional[Mapping[str, Any]] = None,
    observation_id: str = "",
    source_id: str = "",
) -> list[PassiveFindingV1]:
    """Evaluate the ten passive rules without making a request.

    Findings are observations only.  The returned records are suitable for a
    knowledge graph ``observed`` node, never a validated vulnerability.
    """

    metadata = metadata if isinstance(metadata, Mapping) else {}
    normalized = _headers(headers)
    result: list[PassiveFindingV1] = []
    scheme = ""
    try:
        scheme = urlsplit(_text(url, 8000)).scheme.lower()
    except ValueError:
        pass

    if not _header_value(normalized, "content-security-policy"):
        result.append(_finding("missing-csp", url, {"header": "content-security-policy"}, observation_id, source_id))
    if scheme == "https" and not _header_value(normalized, "strict-transport-security"):
        result.append(_finding("missing-hsts", url, {"header": "strict-transport-security", "transport": "https"}, observation_id, source_id))
    if not _header_value(normalized, "x-frame-options") and "frame-ancestors" not in _header_value(normalized, "content-security-policy").lower():
        result.append(_finding("missing-xfo", url, {"header": "x-frame-options"}, observation_id, source_id))

    cookies = _cookie_rows(normalized, metadata)
    for cookie in cookies:
        name = cookie["name"]
        attributes = cookie["attributes"]
        if "httponly" not in attributes:
            result.append(_finding("cookie-httponly", url, {"cookie_name": name, "attribute": "HttpOnly"}, observation_id, source_id))
        if scheme == "https" and "secure" not in attributes:
            result.append(_finding("cookie-secure", url, {"cookie_name": name, "attribute": "Secure", "transport": "https"}, observation_id, source_id))
        if not any(item.startswith("samesite") for item in attributes):
            result.append(_finding("cookie-samesite", url, {"cookie_name": name, "attribute": "SameSite"}, observation_id, source_id))

    try:
        query_names = [name.lower() for name, _ in parse_qsl(urlsplit(_text(url, 8000)).query, keep_blank_values=True)]
    except ValueError:
        query_names = []
    sensitive = [name for name in query_names if name in _SENSITIVE_QUERY_NAMES or any(token in name for token in ("token", "secret", "password", "key"))]
    if sensitive:
        result.append(_finding("sensitive-query-param", url, {"parameter_names": sorted(set(sensitive))}, observation_id, source_id))

    banner_headers = [name for name in ("server", "x-powered-by", "x-aspnet-version") if _header_value(normalized, name)]
    if banner_headers:
        result.append(_finding("server-banner", url, {"headers": banner_headers}, observation_id, source_id))

    sensitive_response = bool(metadata.get("sensitive") or metadata.get("auth_required") or metadata.get("contains_private_data"))
    if sensitive_response and not _header_value(normalized, "cache-control"):
        result.append(_finding("cache-control-missing", url, {"header": "cache-control", "sensitive_response": True}, observation_id, source_id))

    acao = _header_value(normalized, "access-control-allow-origin")
    if acao.strip() == "*":
        result.append(_finding("cors-wildcard", url, {"header": "access-control-allow-origin", "value": "*", "credentials": _header_value(normalized, "access-control-allow-credentials")}, observation_id, source_id))
    return result


def _capture_signature(captures: Any) -> tuple[int, tuple[str, ...]]:
    rows = list(captures() if callable(captures) else (captures or []))
    signatures: list[str] = []
    for row in rows:
        if isinstance(row, Mapping):
            signatures.append("|".join(str(row.get(key, "")) for key in ("id", "event_id", "url", "method", "timestamp")))
        else:
            signatures.append(str(row))
    return len(rows), tuple(signatures)


def wait_for_quiescence(
    captures: Any,
    settle_ms: int,
    max_wait_ms: int,
) -> dict[str, Any]:
    """Wait for a capture source to stop changing, with a hard ceiling.

    A concrete list is already a snapshot and returns immediately.  A callable
    source is polled with a bounded interval, which makes the same contract
    usable by a browser adapter without importing asyncio or Playwright here.
    """

    try:
        settle = max(0, int(settle_ms))
    except (TypeError, ValueError):
        settle = 0
    try:
        maximum = max(0, int(max_wait_ms))
    except (TypeError, ValueError):
        maximum = 0
    if maximum == 0 or not callable(captures):
        count, _ = _capture_signature(captures)
        return {"settled": True, "waited_ms": 0, "capture_count": count}

    start = time.monotonic()
    previous = _capture_signature(captures)
    stable_since = start
    while True:
        now = time.monotonic()
        elapsed_ms = int((now - start) * 1000)
        if elapsed_ms >= maximum:
            count, _ = previous
            return {"settled": False, "waited_ms": min(elapsed_ms, maximum), "capture_count": count}
        time.sleep(min(0.05, max(0.001, (maximum - elapsed_ms) / 1000)))
        current = _capture_signature(captures)
        if current != previous:
            previous = current
            stable_since = time.monotonic()
            continue
        if (time.monotonic() - stable_since) * 1000 >= settle:
            count, _ = current
            waited = int((time.monotonic() - start) * 1000)
            return {"settled": True, "waited_ms": min(waited, maximum), "capture_count": count}


__all__ = ["PASSIVE_RULES", "PassiveFindingV1", "run_passive_rules", "wait_for_quiescence"]
