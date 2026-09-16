"""Exact, fresh, target-attributed OOB correlation helpers."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Literal, Optional
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field


CorrelationStatus = Literal["correlated", "missing", "stale", "ambiguous"]


class OobCorrelationResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    schema_version: Literal["1.0"] = "1.0"
    correlation_id: str
    status: CorrelationStatus
    matched_count: int = 0
    target_attributed: bool = False
    stale_callback: bool = False
    interaction_digests: List[str] = Field(default_factory=list)
    issued_at: Optional[str] = None
    observed_at: Optional[str] = None
    fresh_callback_count: int = 0
    stale_callback_count: int = 0
    attributed_callback_count: int = 0
    unattributed_callback_count: int = 0
    token_match: bool = False
    domain_match: bool = False
    control_status: Literal["not_checked", "clean", "contaminated"] = "not_checked"
    control_interaction_digests: List[str] = Field(default_factory=list)
    reproduction_status: Literal["not_checked", "fresh", "reused", "inconclusive"] = "not_checked"
    reason: str = ""


def _strings(value: Any) -> Iterable[str]:
    if isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, str):
        yield value


def _contains_exact(value: Any, correlation_id: str) -> bool:
    pattern = rf"(?<![a-z0-9]){re.escape(correlation_id)}(?![a-z0-9])"
    return any(re.search(pattern, item, flags=re.IGNORECASE) for item in _strings(value))


def _normalise_domain(value: str) -> str:
    """Return only a host name for exact target attribution.

    OOB adapters disagree on whether they return a host, URL, or a raw request
    line.  Comparing a normalised host with a substring would allow
    ``expected.example`` to match ``not-expected.example``; attribution is
    therefore performed with a token-boundary check below.
    """
    raw = str(value or "").strip().lower().rstrip(".")
    if not raw:
        return ""
    parsed = urlsplit(raw if "://" in raw else f"//{raw}")
    return (parsed.hostname or raw.split("/", 1)[0]).lower().rstrip(".")


def _contains_exact_domain(value: Any, expected_domain: str) -> bool:
    expected = _normalise_domain(expected_domain)
    if not expected:
        return False
    pattern = rf"(?<![a-z0-9.-]){re.escape(expected)}(?![a-z0-9.-])"
    for item in _strings(value):
        if re.search(pattern, item.lower()):
            return True
        parsed = urlsplit(item.strip())
        if parsed.hostname and parsed.hostname.lower().rstrip(".") == expected:
            return True
    return False


def _parse_timestamp(value: Any) -> Optional[datetime]:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        numeric = float(value)
        if numeric > 10_000_000_000:
            numeric /= 1000.0
        try:
            return datetime.fromtimestamp(numeric, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    raw = str(value).strip()
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)


def _interaction_timestamp(interaction: Dict[str, Any]) -> Optional[datetime]:
    for key in ("timestamp", "created_at", "createdAt", "date", "time"):
        parsed = _parse_timestamp(interaction.get(key))
        if parsed:
            return parsed
    return None


def _digest(interaction: Dict[str, Any]) -> str:
    # Digests let the evidence layer refer to a callback without retaining a
    # raw request that might contain query data or secrets.
    payload = json.dumps(interaction, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


def _timestamp_iso(value: Optional[datetime]) -> Optional[str]:
    return value.astimezone(timezone.utc).isoformat() if value else None


def correlate_interactions(
    correlation_id: str,
    interactions: Iterable[Dict[str, Any]],
    *,
    expected_domain: str = "",
    issued_at: Optional[datetime] = None,
    now: Optional[datetime] = None,
    control_interactions: Iterable[Dict[str, Any]] = (),
    control_correlation_id: str = "",
) -> OobCorrelationResult:
    """Return a safe correlation decision from raw adapter interactions.

    A match is accepted only when the correlation token appears as a complete
    token, not as a substring of another token. If timestamps are available,
    callbacks older than the issued time are rejected. A callback also needs
    to contain the expected callback domain (or the exact token when no domain
    is supplied) to establish run attribution.
    """
    cid = str(correlation_id or "").strip()
    if not cid:
        return OobCorrelationResult(correlation_id="", status="missing", reason="Correlation ID is empty.")
    expected = _normalise_domain(expected_domain)
    issued = (
        issued_at.astimezone(timezone.utc)
        if issued_at and issued_at.tzinfo
        else issued_at.replace(tzinfo=timezone.utc) if issued_at else None
    )
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)

    fresh: List[Dict[str, Any]] = []
    stale_count = 0
    attributed_count = 0
    missing_timestamp_count = 0
    for interaction in interactions or []:
        if not isinstance(interaction, dict) or not _contains_exact(interaction, cid):
            continue
        timestamp = _interaction_timestamp(interaction)
        if issued and timestamp is None:
            # A caller that supplies an issue time is asking for a fresh poll.
            # A callback without an adapter timestamp cannot prove freshness.
            missing_timestamp_count += 1
            continue
        if issued and timestamp and timestamp < issued:
            stale_count += 1
            continue
        if timestamp and timestamp > current:
            # Future-dated callbacks are not accepted as proof. They remain
            # diagnostic through the stale flag rather than being promoted.
            stale_count += 1
            continue
        fresh.append(interaction)
        attributed = bool(expected and _contains_exact_domain(interaction, expected))
        if attributed or (not expected and _contains_exact(interaction, cid)):
            attributed_count += 1

    control_id = str(control_correlation_id or "").strip()
    control_digests: List[str] = []
    if control_id:
        control_digests = sorted({
            _digest(item)
            for item in control_interactions or []
            if isinstance(item, dict) and _contains_exact(item, control_id)
        })
    control_status = "not_checked" if not control_id else (
        "contaminated" if control_digests else "clean"
    )

    common = {
        "issued_at": _timestamp_iso(issued),
        "observed_at": _timestamp_iso(current),
        "fresh_callback_count": len(fresh),
        "stale_callback_count": stale_count,
        "attributed_callback_count": attributed_count,
        "control_status": control_status,
        "control_interaction_digests": control_digests,
        "token_match": bool(fresh or stale_count or missing_timestamp_count),
    }
    if not fresh:
        return OobCorrelationResult(
            correlation_id=cid,
            status="stale" if stale_count else "missing",
            stale_callback=bool(stale_count),
            reason=(
                "Only stale callbacks matched."
                if stale_count
                else "Freshness could not be established for the callback."
                if missing_timestamp_count
                else "No exact callback matched."
            ),
            **common,
        )
    digests = [_digest(item) for item in fresh]
    if len(set(digests)) != len(digests) or len(fresh) != 1:
        return OobCorrelationResult(
            correlation_id=cid,
            status="ambiguous",
            matched_count=len(fresh),
            interaction_digests=sorted(set(digests)),
            reason=(
                "Duplicate callback records prevent unique evidence attribution."
                if len(set(digests)) != len(digests)
                else "Multiple fresh callbacks prevent unique run attribution."
            ),
            **common,
        )
    if attributed_count != len(fresh):
        return OobCorrelationResult(
            correlation_id=cid,
            status="ambiguous",
            matched_count=len(fresh),
            interaction_digests=digests,
            unattributed_callback_count=len(fresh) - attributed_count,
            reason="A matching callback was not consistently attributed to the expected domain.",
            **common,
        )
    return OobCorrelationResult(
        correlation_id=cid,
        status="correlated",
        matched_count=len(fresh),
        target_attributed=True,
        interaction_digests=digests,
        unattributed_callback_count=len(fresh) - attributed_count,
        domain_match=bool(expected),
        reason="Exact fresh callback matched the expected domain.",
        **common,
    )


def correlate_reproduction(
    correlation_id: str,
    interactions: Iterable[Dict[str, Any]],
    *,
    expected_domain: str = "",
    issued_at: Optional[datetime] = None,
    now: Optional[datetime] = None,
    original: Optional[OobCorrelationResult] = None,
    control_interactions: Iterable[Dict[str, Any]] = (),
    control_correlation_id: str = "",
) -> OobCorrelationResult:
    """Correlate a second clean poll without reusing the first proof.

    The helper deliberately returns ``inconclusive`` when the reproduction
    points at the same callback digest.  A retest may use the same target and
    payload family, but it must obtain a new callback event.
    """
    result = correlate_interactions(
        correlation_id,
        interactions,
        expected_domain=expected_domain,
        issued_at=issued_at,
        now=now,
        control_interactions=control_interactions,
        control_correlation_id=control_correlation_id,
    )
    if original and set(result.interaction_digests) & set(original.interaction_digests):
        return result.model_copy(update={
            "status": "ambiguous",
            "reproduction_status": "reused",
            "reason": "Reproduction reused an earlier callback digest.",
        })
    if result.status == "correlated":
        return result.model_copy(update={"reproduction_status": "fresh"})
    return result.model_copy(update={"reproduction_status": "inconclusive"})


def build_oob_metadata(
    result: OobCorrelationResult,
    *,
    reproduction: Optional[OobCorrelationResult] = None,
) -> Dict[str, Any]:
    """Produce the typed, redacted metadata consumed by proof validators."""
    return {
        "correlation_id": result.correlation_id,
        "correlation_status": result.status,
        "target_attributed": result.target_attributed,
        "attributed": result.target_attributed,
        "stale_callback": result.stale_callback,
        "fresh_callback_count": result.fresh_callback_count,
        "stale_callback_count": result.stale_callback_count,
        "interaction_digests": list(result.interaction_digests),
        "control_status": result.control_status,
        "control_without_callback": result.control_status == "clean",
        "reproduction_status": reproduction.reproduction_status if reproduction else "not_checked",
        "reproduction_correlated": bool(reproduction and reproduction.status == "correlated"),
    }


__all__ = [
    "OobCorrelationResult",
    "correlate_interactions",
    "correlate_reproduction",
    "build_oob_metadata",
]
