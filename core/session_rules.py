"""Session directives for recon without credential capture."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Tuple
from urllib.parse import urlsplit


def _text(value: Any, limit: int = 500) -> str:
    return str(value or "").strip()[:limit]


def _domain(value: Any) -> str:
    raw = _text(value, 2000).lower()
    try:
        parsed = urlsplit(raw if "://" in raw else f"https://{raw}")
        return (parsed.hostname or raw).lower().rstrip(".")
    except ValueError:
        return raw.split("/", 1)[0].split(":", 1)[0]


def _names(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, (list, tuple, set, frozenset)):
        values = value
    elif not isinstance(value, (str, bytes, Mapping)) and hasattr(value, "__iter__"):
        values = list(value)
    else:
        values = [value]
    result: list[str] = []
    for item in values:
        if isinstance(item, Mapping):
            item = item.get("name") or item.get("key")
        name = _text(item, 200)
        if name and name not in result:
            result.append(name)
    return tuple(result)


def _expired_marker(*values: Any) -> bool:
    text = " ".join(_text(value, 200).lower() for value in values)
    return any(marker in text for marker in ("expired", "revoked", "invalid_session", "stale_session"))


@dataclass(frozen=True)
class SessionDirectiveV1:
    domain: str = ""
    session_id: str = ""
    identity_id: str = ""
    auth_context_id: str = ""
    action: str = "anonymous"
    cookie_names: Tuple[str, ...] = ()
    header_names: Tuple[str, ...] = ()
    storage_state_present: bool = False
    reason: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "domain", _domain(self.domain))
        for field_name in ("session_id", "identity_id", "auth_context_id", "reason"):
            object.__setattr__(self, field_name, _text(getattr(self, field_name), 500))
        object.__setattr__(self, "action", _text(self.action or "anonymous", 40).lower())
        if self.action not in {"attach", "anonymous", "block_expired", "require_refresh"}:
            object.__setattr__(self, "action", "require_refresh")
        object.__setattr__(self, "cookie_names", _names(self.cookie_names))
        object.__setattr__(self, "header_names", _names(self.header_names))
        object.__setattr__(self, "storage_state_present", bool(self.storage_state_present))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "domain": self.domain,
            "session_id": self.session_id,
            "identity_id": self.identity_id,
            "auth_context_id": self.auth_context_id,
            "action": self.action,
            "cookie_names": list(self.cookie_names),
            "header_names": list(self.header_names),
            "storage_state_present": self.storage_state_present,
            "reason": self.reason,
        }

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


def resolve_session_for_recon(
    domain: str,
    session_id: str = "",
    identity_id: str = "",
    auth_context_id: str = "",
) -> SessionDirectiveV1:
    """Resolve only session metadata; never load or infer credential values."""

    normalized_domain = _domain(domain)
    session = _text(session_id, 500)
    identity = _text(identity_id, 500)
    auth = _text(auth_context_id, 500)
    if not session:
        return SessionDirectiveV1(
            domain=normalized_domain,
            action="anonymous",
            reason="no_session_context",
        )
    if _expired_marker(session, auth):
        return SessionDirectiveV1(
            domain=normalized_domain,
            session_id=session,
            identity_id=identity,
            auth_context_id=auth,
            action="block_expired",
            reason="session_expired_or_revoked",
        )
    if not identity or not auth:
        return SessionDirectiveV1(
            domain=normalized_domain,
            session_id=session,
            identity_id=identity,
            auth_context_id=auth,
            action="require_refresh",
            reason="session_identity_or_auth_context_missing",
        )
    return SessionDirectiveV1(
        domain=normalized_domain,
        session_id=session,
        identity_id=identity,
        auth_context_id=auth,
        action="attach",
        reason="operator_session_context_available",
        storage_state_present=True,
    )


def attach_session_to_kwargs(
    domain: str,
    kwargs: Mapping[str, Any],
) -> tuple[dict[str, Any], SessionDirectiveV1]:
    """Return request kwargs plus a redacted session directive.

    Only identifiers and header/cookie *names* are copied.  Values supplied by
    a credential store are intentionally not accepted by this adapter.
    """

    original = dict(kwargs or {})
    directive = resolve_session_for_recon(
        domain,
        session_id=original.get("session_id") or original.get("_nexus_session_id") or "",
        identity_id=original.get("identity_id") or original.get("_nexus_identity_id") or "",
        auth_context_id=original.get("auth_context_id") or original.get("_nexus_auth_context_id") or "",
    )
    headers = original.get("headers") if isinstance(original.get("headers"), Mapping) else {}
    cookies = original.get("cookies") if isinstance(original.get("cookies"), Mapping) else {}
    directive = SessionDirectiveV1(
        domain=directive.domain,
        session_id=directive.session_id,
        identity_id=directive.identity_id,
        auth_context_id=directive.auth_context_id,
        action=directive.action,
        cookie_names=_names(original.get("cookie_names") or cookies.keys()),
        header_names=_names(original.get("header_names") or headers.keys()),
        storage_state_present=bool(original.get("storage_state_present") or original.get("storage_state")) or directive.storage_state_present,
        reason=directive.reason,
    )
    output = dict(original)
    # No secret values are copied into a request.  The runner/store that owns
    # the authorized context may interpret this directive separately.
    output.pop("cookies", None)
    output.pop("headers", None)
    output["session"] = directive.to_dict()
    output["session_action"] = directive.action
    return output, directive


def build_session_directives(
    domains_or_sessions: Any,
    session_id: str = "",
    identity_id: str = "",
    auth_context_id: str = "",
) -> list[SessionDirectiveV1]:
    """Build directives for one domain or a list of session projections.

    Accepted rows contain only metadata such as ``domain``, ``session_id``,
    ``identity_id``, ``auth_context_id``, ``cookie_names``, ``header_names``,
    and ``storage_state_present``.  Credential values are intentionally not a
    valid input to this façade.
    """

    value = domains_or_sessions
    if isinstance(value, Mapping):
        nested = value.get("sessions") or value.get("directives")
        rows = list(nested) if isinstance(nested, (list, tuple, set, frozenset)) else [value]
    elif isinstance(value, (list, tuple, set, frozenset)):
        rows = list(value)
    else:
        rows = [value]

    result: list[SessionDirectiveV1] = []
    for row in rows:
        data = row if isinstance(row, Mapping) else {}
        domain = data.get("domain") or data.get("url") or (row if isinstance(row, str) else "")
        directive = resolve_session_for_recon(
            str(domain),
            session_id=str(data.get("session_id") or data.get("_nexus_session_id") or (session_id if len(rows) == 1 else "")),
            identity_id=str(data.get("identity_id") or data.get("_nexus_identity_id") or (identity_id if len(rows) == 1 else "")),
            auth_context_id=str(data.get("auth_context_id") or data.get("_nexus_auth_context_id") or (auth_context_id if len(rows) == 1 else "")),
        )
        result.append(SessionDirectiveV1(
            domain=directive.domain,
            session_id=directive.session_id,
            identity_id=directive.identity_id,
            auth_context_id=directive.auth_context_id,
            action=str(data.get("action") or directive.action),
            cookie_names=data.get("cookie_names") or (),
            header_names=data.get("header_names") or (),
            storage_state_present=data.get("storage_state_present", directive.storage_state_present),
            reason=str(data.get("reason") or directive.reason),
        ))
    return result


__all__ = [
    "SessionDirectiveV1",
    "resolve_session_for_recon",
    "attach_session_to_kwargs",
    "build_session_directives",
]
