"""Technology-fingerprint to policy wiring for Phase 2C.

Fingerprints are observations, not authorization and not vulnerability
findings.  The wiring layer only adds deterministic category hints and
exclusions for a planner; a validator still decides whether evidence proves a
finding.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Tuple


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


def _text(value: Any, limit: int = 500) -> str:
    return str(value or "").strip()[:limit]


def _values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return list(value)
    return [value]


def _unique(values: Iterable[Any]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values or ():
        item = _text(value, 300).lower().replace("-", "_")
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return tuple(result)


def _capability_name(value: Any) -> str:
    data = _mapping(value)
    return _text(data.get("tool_name") or data.get("public_name") or data.get("name") or value, 500)


def _capability_category(value: Any) -> str:
    data = _mapping(value)
    return _text(data.get("category") or data.get("family") or "", 120).lower().replace("-", "_")


def _fingerprint_rows(fingerprints: Any) -> list[Mapping[str, Any]]:
    if isinstance(fingerprints, Mapping):
        nested = fingerprints.get("fingerprints")
        if isinstance(nested, (list, tuple)):
            fingerprints = nested
        else:
            fingerprints = [fingerprints]
    rows: list[Mapping[str, Any]] = []
    for item in _values(fingerprints):
        data = _mapping(item)
        if data:
            rows.append(data)
    return rows


@dataclass(frozen=True)
class TechWiringV1:
    wiring_id: str = ""
    fingerprint_id: str = ""
    family: str = ""
    name: str = ""
    version_status: str = "unknown"
    confidence: str = "unknown"
    enabled_categories: Tuple[str, ...] = ()
    skipped_tools: Tuple[str, ...] = ()
    skip_reason: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "fingerprint_id", _text(self.fingerprint_id, 500))
        object.__setattr__(self, "family", _text(self.family, 100).lower().replace("-", "_"))
        object.__setattr__(self, "name", _text(self.name, 300))
        object.__setattr__(self, "version_status", _text(self.version_status or "unknown", 100).lower())
        object.__setattr__(self, "confidence", _text(self.confidence or "unknown", 50).lower())
        object.__setattr__(self, "enabled_categories", _unique(self.enabled_categories))
        object.__setattr__(self, "skipped_tools", _unique(self.skipped_tools))
        object.__setattr__(self, "skip_reason", _text(self.skip_reason, 500))
        if not self.wiring_id:
            material = {
                "fingerprint_id": self.fingerprint_id,
                "family": self.family,
                "name": self.name.lower(),
                "version_status": self.version_status,
                "enabled_categories": list(self.enabled_categories),
                "skipped_tools": list(self.skipped_tools),
                "skip_reason": self.skip_reason,
            }
            digest = hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:20]
            object.__setattr__(self, "wiring_id", f"twire_{digest}")
        else:
            object.__setattr__(self, "wiring_id", _text(self.wiring_id, 120))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "wiring_id": self.wiring_id,
            "fingerprint_id": self.fingerprint_id,
            "family": self.family,
            "name": self.name,
            "version_status": self.version_status,
            "confidence": self.confidence,
            "enabled_categories": list(self.enabled_categories),
            "skipped_tools": list(self.skipped_tools),
            "skip_reason": self.skip_reason,
        }

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


def _family_key(family: str, name: str) -> str:
    return f"{family.lower()}:{name.lower()}"


def _rule_for(family: str, name: str) -> tuple[set[str], set[str], str]:
    text = f"{family} {name}".lower()
    enabled: set[str] = set()
    skipped: set[str] = set()
    reason = ""
    if any(marker in text for marker in ("php", "laravel", "wordpress", "wp")):
        enabled.update({"sqli", "xss", "lfi", "ssti"})
        # PHP/WordPress fingerprints are not enough to assert a NoSQL
        # backend; leave that family out of the suggested attack categories.
        reason = "nosql_not_indicated"
    if any(marker in text for marker in ("django", "flask", "spring")):
        enabled.update({"ssti", "sqli", "xss"})
    if any(marker in text for marker in ("node", "react", "angular", "vue")):
        enabled.update({"xss_dom", "prototype_pollution", "cors"})
        skipped.add("ssti_tester")
    if "graphql" in text:
        enabled.add("graphql")
    if any(marker in text for marker in ("cloudflare", "waf")):
        enabled.add("pacing")
        skipped.add("xxe_tester")
        reason = reason or "waf_requires_pacing"
    return enabled, skipped, reason


def _matching_override(overrides: Any, family: str, name: str) -> Mapping[str, Any]:
    data = _mapping(overrides)
    candidates = [
        _family_key(family, name),
        family,
        name.lower(),
        "default",
    ]
    for key in candidates:
        value = data.get(key)
        if isinstance(value, Mapping):
            return value
    return {}


def wire_technology_to_policy(
    fingerprints: Any,
    capabilities: Any = None,
    overrides: Any = None,
) -> list[TechWiringV1]:
    """Create one immutable wiring record per observed fingerprint."""

    capability_rows = list(_values(capabilities))
    capability_names = [_capability_name(item) for item in capability_rows]
    result: list[TechWiringV1] = []
    for index, fingerprint in enumerate(_fingerprint_rows(fingerprints)):
        family = _text(fingerprint.get("family") or fingerprint.get("kind") or "unknown", 100).lower().replace("-", "_")
        name = _text(fingerprint.get("name") or fingerprint.get("product") or fingerprint.get("technology") or "unknown", 300)
        status = _text(fingerprint.get("version_status") or fingerprint.get("status") or "unknown", 100).lower()
        confidence = _text(fingerprint.get("confidence") or fingerprint.get("confidence_score") or "unknown", 50).lower()
        fingerprint_id = _text(fingerprint.get("fingerprint_id") or fingerprint.get("id") or f"fp_{index + 1}", 500)
        enabled, skipped, reason = _rule_for(family, name)

        if any(marker in status for marker in ("conflict", "contradict", "inconclusive")):
            reason = "threshold_high"
            skipped.update(
                item for item in capability_names
                if any(marker in item.lower() for marker in ("rce", "command", "deserialization", "upload", "race"))
            )

        override = _matching_override(overrides, family, name)
        if override.get("enabled_categories") is not None:
            enabled = set(_unique(override.get("enabled_categories")))
        skipped.update(_unique(override.get("skipped_tools") or override.get("skip_tools")))
        if override.get("skip_reason"):
            reason = _text(override.get("skip_reason"), 500)

        result.append(TechWiringV1(
            fingerprint_id=fingerprint_id,
            family=family,
            name=name,
            version_status=status,
            confidence=confidence,
            enabled_categories=tuple(sorted(enabled)),
            skipped_tools=tuple(sorted(skipped)),
            skip_reason=reason,
        ))
    return result


def wire_technology(
    fingerprints: Any,
    capabilities: Any = None,
    overrides: Any = None,
) -> list[TechWiringV1]:
    """Stable short-name façade for the technology wiring adapter."""

    return wire_technology_to_policy(fingerprints, capabilities, overrides)


def _tool_matches(tool_name: str, skipped: str) -> bool:
    tool = tool_name.lower().replace("-", "_")
    item = skipped.lower().replace("-", "_")
    return tool == item or tool.endswith(item) or item.endswith(tool)


def _category_excluded(wiring: TechWiringV1, category: str) -> bool:
    value = _text(category, 100).lower().replace("-", "_")
    text = f"{wiring.family} {wiring.name}".lower()
    if value in {"nosql", "nosql_injection"} and any(marker in text for marker in ("php", "laravel", "wordpress", "wp")):
        return True
    if value in {"ssti", "template_injection"} and any(marker in text for marker in ("node", "react", "angular", "vue")):
        return True
    if value in {"xxe", "xml_external_entity"} and any(marker in text for marker in ("waf", "cloudflare")):
        return True
    return False


def wiring_allows(wirings: Iterable[TechWiringV1], tool_name: str, category: str) -> tuple[bool, str]:
    """Return ``(allowed, reason)`` for a tool/category pair."""

    rows: list[TechWiringV1] = []
    valid_fields = {
        "wiring_id", "fingerprint_id", "family", "name", "version_status",
        "confidence", "enabled_categories", "skipped_tools", "skip_reason",
    }
    for item in wirings:
        if isinstance(item, TechWiringV1):
            rows.append(item)
            continue
        data = {
            key: value
            for key, value in dict(_mapping(item)).items()
            if key in valid_fields
        }
        if data:
            rows.append(TechWiringV1(**data))
    if not rows:
        return True, ""
    for wiring in rows:
        if any(_tool_matches(tool_name, skipped) for skipped in wiring.skipped_tools):
            return False, wiring.skip_reason or "tech_excluded"
        if _category_excluded(wiring, category):
            return False, "tech_excluded"
    category_value = _text(category, 100).lower().replace("-", "_")
    if any(category_value in set(wiring.enabled_categories) for wiring in rows):
        return True, ""
    # Unknown technology does not create a false exclusion.  It simply offers
    # no positive wiring hint and leaves registry policy authoritative.
    if all(wiring.family == "unknown" for wiring in rows):
        return True, ""
    return True, ""


__all__ = ["TechWiringV1", "wire_technology_to_policy", "wire_technology", "wiring_allows"]
