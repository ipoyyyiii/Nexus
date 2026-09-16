"""Deterministic policy and ledger helpers for out-of-band probes.

OOB interaction is an observation channel, never a finding by itself.  This
module keeps the per-family attempt budget and the redacted ledger shape in a
small dependency-free boundary so tools can share the same rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Literal

from core.redact import redact


OobStatus = Literal["correlated", "missing", "stale", "ambiguous"]

DEFAULT_OOB_BUDGETS = {
    "ssrf": 8,
    "xxe": 4,
    "log4j": 5,
    "rce": 6,
}


def _family(value: Any) -> str:
    key = str(value or "").strip().lower().replace("-", "_")
    return {
        "blind_ssrf": "ssrf",
        "oob_ssrf": "ssrf",
        "blind_xxe": "xxe",
        "log_shell": "log4j",
        "log4shell": "log4j",
        "oob_rce": "rce",
    }.get(key, key)


def oob_budget(policy: Any, vuln_type: str) -> int:
    """Return a family ceiling tightened by an optional attack policy."""

    family = _family(vuln_type)
    ceiling = int(DEFAULT_OOB_BUDGETS.get(family, 0))
    if ceiling <= 0:
        return 0
    if policy is None:
        return ceiling
    try:
        from core.attack_policy import budget_for

        return max(0, min(ceiling, int(budget_for(policy, f"{family}_oob"))))
    except Exception:
        return 0


def resolve_points(points: Iterable[Any] | None, params: Iterable[Any] | None, budget: int) -> list[Any]:
    """Choose insertion points deterministically without sending anything."""

    values = list(points or [])
    if not values:
        values = list(params or [])
    return values[: max(0, int(budget))]


@dataclass(frozen=True)
class OobLedgerV1:
    correlation_id: str
    callback_domain: str = ""
    vuln_type: str = ""
    issued_at: str = ""
    poll_duration: float = 0.0
    status: OobStatus = "missing"
    matched_count: int = 0
    target_attributed: bool = False
    stale_callback: bool = False
    interaction_digests: tuple[str, ...] = ()
    injection_attempts: int = 0
    protocols_seen: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return redact({
            "schema_version": "1.0",
            "correlation_id": self.correlation_id,
            "callback_domain": self.callback_domain,
            "vuln_type": self.vuln_type,
            "issued_at": self.issued_at,
            "poll_duration": max(0.0, float(self.poll_duration)),
            "status": self.status,
            "matched_count": max(0, int(self.matched_count)),
            "target_attributed": bool(self.target_attributed),
            "stale_callback": bool(self.stale_callback),
            "interaction_digests": list(self.interaction_digests),
            "injection_attempts": max(0, int(self.injection_attempts)),
            "protocols_seen": list(self.protocols_seen),
        })

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


def ledger_from_correlation(
    correlation: Any,
    *,
    vuln_type: str,
    callback_domain: str = "",
    issued_at: Any = None,
    poll_duration: float = 0.0,
    injection_attempts: int = 0,
    interactions: Iterable[dict[str, Any]] = (),
) -> OobLedgerV1:
    """Create a redacted ledger from the existing correlation result."""

    timestamp = ""
    if issued_at is not None:
        if isinstance(issued_at, datetime):
            value = issued_at if issued_at.tzinfo else issued_at.replace(tzinfo=timezone.utc)
            timestamp = value.astimezone(timezone.utc).isoformat()
        else:
            timestamp = str(issued_at)[:100]
    protocols = tuple(sorted({
        str(item.get("protocol") or "unknown")
        for item in interactions or ()
        if isinstance(item, dict)
    }))
    return OobLedgerV1(
        correlation_id=str(getattr(correlation, "correlation_id", "") or ""),
        callback_domain=callback_domain,
        vuln_type=_family(vuln_type),
        issued_at=timestamp,
        poll_duration=poll_duration,
        status=str(getattr(correlation, "status", "missing") or "missing"),
        matched_count=int(getattr(correlation, "matched_count", 0) or 0),
        target_attributed=bool(getattr(correlation, "target_attributed", False)),
        stale_callback=bool(getattr(correlation, "stale_callback", False)),
        interaction_digests=tuple(getattr(correlation, "interaction_digests", ()) or ()),
        injection_attempts=injection_attempts,
        protocols_seen=protocols,
    )


__all__ = [
    "DEFAULT_OOB_BUDGETS",
    "OobLedgerV1",
    "ledger_from_correlation",
    "oob_budget",
    "resolve_points",
]
