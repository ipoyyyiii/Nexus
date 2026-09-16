"""Mission-scoped URL boundary for Phase 2C.

The scan context is the small, deterministic boundary shared by recon
planners and tool adapters.  It is intentionally independent from the
database, browser, and tool runner: callers can construct it before dispatch
and reject a URL without starting a tool.

This module does not grant authorization.  ``is_local_lab`` and the host/port
allowlist are projections of authorization that was already decided by the
control plane.  The context only makes that decision explicit and reusable.
"""

from __future__ import annotations

import hashlib
import fnmatch
import ipaddress
import json
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Tuple
from urllib.parse import urljoin, urlsplit, urlunsplit


_SUPPORTED_SCHEMES = {"http", "https"}


def _as_mapping(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    if hasattr(value, "model_dump"):
        try:
            result = value.model_dump(mode="json")
            if isinstance(result, Mapping):
                return result
        except Exception:
            pass
    if hasattr(value, "__dict__"):
        try:
            return vars(value)
        except TypeError:
            pass
    return {}


def _values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return list(value)
    return [value]


def _clean_text(value: Any, limit: int = 2000) -> str:
    return str(value or "").strip()[:limit]


def _default_port(scheme: str) -> int:
    return 443 if scheme.lower() == "https" else 80


def _is_local_lab_hostname(hostname: str) -> bool:
    host = str(hostname or "").lower().rstrip(".")
    if not host:
        return False
    if host in {"localhost", "host.docker.internal"} or "." not in host:
        return True
    if host.endswith((".local", ".test", ".internal", ".invalid")):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return bool(
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
    )


def _scope_explicitly_allows_local(raw: Mapping[str, Any], hostname: str) -> bool:
    """Project the session's private-lab opt-in into the immutable context.

    The scan context is not an approval authority.  It only records the
    already-authorized session decision so every downstream adapter can see
    the same fact.  Requiring both a local hostname and ``allow_private``
    avoids accidentally marking a public target as a lab just because a
    generic allow rule was supplied.
    """
    if not _is_local_lab_hostname(hostname):
        return False
    for rule in _values(raw.get("scope_rules")):
        if not isinstance(rule, Mapping):
            continue
        if (
            str(rule.get("rule_type") or "").lower() == "allow"
            and bool(rule.get("allow_private", False))
            and fnmatch.fnmatch(
                str(hostname or "").lower().rstrip("."),
                str(rule.get("pattern") or "").lower().strip(),
            )
        ):
            return True
    return False


def _parse_url(value: Any):
    raw = _clean_text(value, 8000)
    if not raw:
        return None
    if raw.startswith(("/", "?")):
        return None
    try:
        parsed = urlsplit(raw)
        # Accessing port eagerly makes malformed ``host:bad`` URLs explicit.
        port = parsed.port
    except (TypeError, ValueError):
        return None
    if parsed.scheme.lower() not in _SUPPORTED_SCHEMES:
        return None
    if not parsed.hostname or parsed.username or parsed.password:
        return None
    return parsed, port


def _canonical_url(value: Any, *, base: str = "") -> str:
    raw = _clean_text(value, 8000)
    if not raw:
        return ""
    if base and raw.startswith(("/", "?")):
        raw = urljoin(base.rstrip("/") + "/", raw)
    parsed_port = _parse_url(raw)
    if parsed_port is None:
        return ""
    parsed, port = parsed_port
    scheme = parsed.scheme.lower()
    host = parsed.hostname.lower().rstrip(".")
    endpoint_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
    # Preserve non-default ports but avoid two spellings of the default port.
    netloc = endpoint_host
    if port is not None and port != _default_port(scheme):
        netloc = f"{endpoint_host}:{port}"
    path = parsed.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    return urlunsplit((scheme, netloc, path, parsed.query, ""))


def _origin(value: Any) -> tuple[str, str, Optional[int], str]:
    canonical = _canonical_url(value)
    if not canonical:
        return "", "", None, ""
    parsed = urlsplit(canonical)
    port = parsed.port
    return (
        parsed.scheme.lower(),
        parsed.hostname.lower().rstrip("."),
        port,
        f"{parsed.scheme.lower()}://{parsed.netloc}",
    )


def _normalize_host_pattern(value: Any) -> str:
    raw = _clean_text(value, 500).lower().rstrip(".")
    if "://" in raw:
        try:
            parsed = urlsplit(raw)
            raw = (parsed.hostname or "").lower().rstrip(".")
        except ValueError:
            return ""
    # Host patterns are not allowed to carry a port in this contract.
    if raw.startswith("[") and "]" in raw:
        raw = raw[1:raw.index("]")]
    if ":" in raw and raw.count(":") == 1:
        raw = raw.rsplit(":", 1)[0]
    return raw


def _unique_strings(values: Iterable[Any], *, limit: int = 200) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        item = _normalize_host_pattern(value)
        if item and item not in seen:
            seen.add(item)
            result.append(item)
        if len(result) >= limit:
            break
    return tuple(result)


def _host_matches(host: str, pattern: str) -> bool:
    host = host.lower().rstrip(".")
    pattern = pattern.lower().rstrip(".")
    if not host or not pattern:
        return False
    if pattern.startswith("*."):
        return host.endswith(pattern[1:]) and host != pattern[2:]
    if pattern.startswith("."):
        return host.endswith(pattern) and host != pattern[1:]
    return host == pattern


def _context_material(ctx: "ScanContextV1") -> dict[str, Any]:
    return {
        "target_origin": ctx.target_origin,
        "allowed_hosts": list(ctx.allowed_hosts),
        "denied_hosts": list(ctx.denied_hosts),
        "allowed_ports": list(ctx.allowed_ports),
        "session_id": ctx.session_id,
        "identity_id": ctx.identity_id,
        "auth_context_id": ctx.auth_context_id,
        "is_local_lab": ctx.is_local_lab,
        "tls_state": ctx.tls_state,
        "tls_reason": ctx.tls_reason,
        "waf_profile_id": ctx.waf_profile_id,
    }


@dataclass(frozen=True)
class ScanContextV1:
    """Immutable, serializable scan boundary.

    Lists are represented as tuples so a caller cannot mutate the allowlist
    after a context has been handed to a tool adapter.  ``to_dict`` converts
    them back to JSON-friendly lists.
    """

    context_id: str = ""
    target_origin: str = ""
    allowed_hosts: Tuple[str, ...] = ()
    denied_hosts: Tuple[str, ...] = ()
    allowed_ports: Tuple[int, ...] = ()
    session_id: str = ""
    identity_id: str = ""
    auth_context_id: str = ""
    is_local_lab: bool = False
    tls_state: str = "not_applicable"
    tls_reason: str = ""
    waf_profile_id: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "target_origin", _canonical_url(self.target_origin))
        object.__setattr__(self, "allowed_hosts", _unique_strings(self.allowed_hosts))
        object.__setattr__(self, "denied_hosts", _unique_strings(self.denied_hosts))
        ports: list[int] = []
        for value in _values(self.allowed_ports):
            try:
                port = int(value)
            except (TypeError, ValueError):
                continue
            if 1 <= port <= 65535 and port not in ports:
                ports.append(port)
        object.__setattr__(self, "allowed_ports", tuple(ports))
        object.__setattr__(self, "context_id", _clean_text(self.context_id, 120))
        for field_name in (
            "session_id", "identity_id", "auth_context_id", "tls_state",
            "tls_reason", "waf_profile_id",
        ):
            object.__setattr__(self, field_name, _clean_text(getattr(self, field_name), 500))
        object.__setattr__(self, "is_local_lab", bool(self.is_local_lab))

    @property
    def digest(self) -> str:
        return scan_context_digest(self)

    def to_dict(self) -> dict[str, Any]:
        result = _context_material(self)
        result.update({
            "schema_version": "1.0",
            "context_id": self.context_id,
            "digest": self.digest,
        })
        return result

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "ScanContextV1":
        data = dict(value or {})
        return cls(
            context_id=data.get("context_id", ""),
            target_origin=data.get("target_origin", data.get("target", "")),
            allowed_hosts=tuple(data.get("allowed_hosts") or ()),
            denied_hosts=tuple(data.get("denied_hosts") or ()),
            allowed_ports=tuple(data.get("allowed_ports") or ()),
            session_id=data.get("session_id", ""),
            identity_id=data.get("identity_id", ""),
            auth_context_id=data.get("auth_context_id", ""),
            is_local_lab=data.get("is_local_lab", False),
            tls_state=data.get("tls_state", "not_applicable"),
            tls_reason=data.get("tls_reason", ""),
            waf_profile_id=data.get("waf_profile_id", ""),
        )


def build_scan_context(
    target: str,
    session_id: str,
    session_context: Any,
    identity_id: str = "",
    auth_context_id: str = "",
) -> ScanContextV1:
    """Build a context from the already-authorized session projection.

    ``session_context`` may be a dict, a Pydantic model, or a lightweight
    object.  The function accepts both origin lists and host/port lists so it
    can bridge the existing local-lab and scope representations without
    importing their database clients.
    """

    raw = _as_mapping(session_context)
    canonical_target = _canonical_url(target)
    if not canonical_target:
        raise ValueError("scan_context_target_invalid")
    scheme, host, port, target_origin = _origin(canonical_target)
    if not host:
        raise ValueError("scan_context_target_invalid")

    origin_values = list(_values(raw.get("allowed_origins")))
    explicit_hosts = list(_values(raw.get("allowed_hosts")))
    explicit_ports = list(_values(raw.get("allowed_ports")))
    origin_hosts: list[str] = []
    origin_ports: list[int] = []
    for origin_value in origin_values:
        parsed = _parse_url(origin_value)
        if parsed is None:
            continue
        origin, origin_port = parsed
        origin_host = (origin.hostname or "").lower().rstrip(".")
        if origin_host:
            origin_hosts.append(origin_host)
        if origin_port is not None:
            origin_ports.append(origin_port)

    allowed_hosts = _unique_strings(explicit_hosts or origin_hosts or [host])
    allowed_ports_values = explicit_ports or origin_ports or [port or _default_port(scheme)]
    allowed_ports: list[int] = []
    for value in allowed_ports_values:
        try:
            candidate = int(value)
        except (TypeError, ValueError):
            continue
        if 1 <= candidate <= 65535 and candidate not in allowed_ports:
            allowed_ports.append(candidate)
    if not allowed_ports:
        allowed_ports = [port or _default_port(scheme)]

    denied_hosts = _unique_strings(
        list(_values(raw.get("denied_hosts")))
        + list(_values(raw.get("deny_hosts")))
    )

    local_lab = bool(
        raw.get("is_local_lab")
        or raw.get("local_lab")
        or raw.get("authorized_local_lab")
        or raw.get("local_lab_authorized")
    )
    local_lab = local_lab or _scope_explicitly_allows_local(raw, host)
    configured_tls_state = _clean_text(raw.get("tls_state"), 80)
    configured_tls_reason = _clean_text(raw.get("tls_reason"), 300)
    if configured_tls_state:
        tls_state = configured_tls_state
        tls_reason = configured_tls_reason
    elif scheme == "https":
        tls_state = "applicable"
        tls_reason = ""
    else:
        tls_state = "not_applicable"
        tls_reason = "tls_not_applicable_http"

    material = {
        "target_origin": target_origin,
        "allowed_hosts": list(allowed_hosts),
        "denied_hosts": list(denied_hosts),
        "allowed_ports": allowed_ports,
        "session_id": _clean_text(session_id, 500),
        "identity_id": _clean_text(identity_id or raw.get("identity_id"), 500),
        "auth_context_id": _clean_text(auth_context_id or raw.get("auth_context_id"), 500),
        "is_local_lab": local_lab,
        "tls_state": tls_state,
        "tls_reason": tls_reason,
        "waf_profile_id": _clean_text(raw.get("waf_profile_id"), 500),
    }
    digest = hashlib.sha256(
        json.dumps(material, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return ScanContextV1(
        context_id=f"sctx_{digest[:16]}",
        target_origin=target_origin,
        allowed_hosts=allowed_hosts,
        denied_hosts=denied_hosts,
        allowed_ports=tuple(allowed_ports),
        session_id=material["session_id"],
        identity_id=material["identity_id"],
        auth_context_id=material["auth_context_id"],
        is_local_lab=local_lab,
        tls_state=tls_state,
        tls_reason=tls_reason,
        waf_profile_id=material["waf_profile_id"],
    )


def scan_context_contains(ctx: ScanContextV1, url: str) -> str:
    """Return the canonical in-context URL, or ``""`` when rejected.

    Scheme, host, and port are all boundaries.  Deny patterns win over allow
    patterns, and a sibling subdomain or port is never implicitly admitted.
    Relative paths are resolved against the context origin for adapters that
    receive browser-relative locators.
    """

    if not isinstance(ctx, ScanContextV1):
        try:
            ctx = ScanContextV1.from_dict(ctx)  # type: ignore[arg-type]
        except Exception:
            return ""
    canonical = _canonical_url(url, base=ctx.target_origin)
    parsed_target = _parse_url(ctx.target_origin)
    parsed_candidate = _parse_url(canonical)
    if parsed_target is None or parsed_candidate is None:
        return ""
    target, target_port = parsed_target
    candidate, candidate_port = parsed_candidate
    target_scheme = target.scheme.lower()
    candidate_scheme = candidate.scheme.lower()
    if candidate_scheme != target_scheme:
        return ""
    candidate_host = candidate.hostname.lower().rstrip(".")
    effective_port = candidate_port or _default_port(candidate_scheme)
    if ctx.allowed_ports and effective_port not in set(ctx.allowed_ports):
        return ""
    if any(_host_matches(candidate_host, pattern) for pattern in ctx.denied_hosts):
        return ""
    if not ctx.allowed_hosts or not any(
        _host_matches(candidate_host, pattern) for pattern in ctx.allowed_hosts
    ):
        return ""
    # If a target was explicitly given with a port, the port allowlist above
    # is authoritative.  Keep this read to make malformed target state fail
    # closed even when a hand-built context omitted allowed_ports.
    if target_port is not None and ctx.allowed_ports and target_port not in set(ctx.allowed_ports):
        return ""
    return canonical


def scan_context_digest(ctx: ScanContextV1) -> str:
    """Return a stable digest for audit correlation and cache keys."""

    if not isinstance(ctx, ScanContextV1):
        ctx = ScanContextV1.from_dict(ctx)  # type: ignore[arg-type]
    payload = json.dumps(_context_material(ctx), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


__all__ = [
    "ScanContextV1",
    "build_scan_context",
    "scan_context_contains",
    "scan_context_digest",
]
