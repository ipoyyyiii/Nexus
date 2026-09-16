"""Deterministic strength/budget policy for Phase 2C adapters.

Attack policy is deliberately separate from validation.  It answers whether
an adapter may spend bounded requests for a category; it never promotes an
observation or candidate into a finding and it never grants mutation or DoS
permission.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Tuple


Strength = str
Threshold = str

_VALID_STRENGTHS = {"low", "medium", "high"}
_STRENGTH_BUDGETS = {"low": 5, "medium": 20, "high": 50}
_DANGEROUS_CATEGORIES = {
    "dos", "denial_of_service", "mutation", "credential", "credential_attempt",
    "upload", "raw_network",
}
_DEFAULT_ENABLED_CATEGORIES = (
    "recon", "perimeter", "browser", "content", "application", "injection",
)
_DEFAULT_DISABLED_CATEGORIES = ("mutation", "dos", "credential")


def _text(value: Any, limit: int = 500) -> str:
    return str(value or "").strip()[:limit]


def _values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return list(value)
    return [value]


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


def _unique(values: Iterable[Any]) -> tuple[str, ...]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values:
        item = _text(value, 120).lower().replace("-", "_")
        if item and item not in seen:
            seen.add(item)
            output.append(item)
    return tuple(output)


def _scan_context_is_recon(scan_context: Any) -> bool:
    data = _mapping(scan_context)
    # A context does not carry a mission phase, so this is intentionally only
    # a conservative marker for explicitly declared recon contexts.
    phase = _text(data.get("phase") or data.get("mission_phase"), 80).lower()
    return phase in {"recon", "scan", "discovery"}


@dataclass(frozen=True)
class AttackPolicyV1:
    policy_id: str = ""
    strength: Strength = "medium"
    threshold: Threshold = "medium"
    enabled_categories: Tuple[str, ...] = _DEFAULT_ENABLED_CATEGORIES
    max_requests_per_endpoint: int = 20
    max_payload_variants: int = 10
    allow_mutation: bool = False
    allow_dos: bool = False

    def __post_init__(self) -> None:
        strength = _text(self.strength, 30).lower()
        threshold = _text(self.threshold, 30).lower()
        if strength not in _VALID_STRENGTHS:
            raise ValueError("attack_policy_strength_invalid")
        if threshold not in _VALID_STRENGTHS:
            raise ValueError("attack_policy_threshold_invalid")
        object.__setattr__(self, "strength", strength)
        object.__setattr__(self, "threshold", threshold)
        object.__setattr__(self, "enabled_categories", _unique(self.enabled_categories))
        try:
            requests = max(1, min(2000, int(self.max_requests_per_endpoint)))
        except (TypeError, ValueError):
            requests = 20
        try:
            variants = max(1, min(200, int(self.max_payload_variants)))
        except (TypeError, ValueError):
            variants = 10
        object.__setattr__(self, "max_requests_per_endpoint", requests)
        object.__setattr__(self, "max_payload_variants", variants)
        # These are hard safety invariants for the Phase 2C recon policy.
        object.__setattr__(self, "allow_mutation", bool(self.allow_mutation) and False)
        object.__setattr__(self, "allow_dos", bool(self.allow_dos) and False)
        if not self.policy_id:
            material = {
                "strength": strength,
                "threshold": threshold,
                "enabled_categories": list(self.enabled_categories),
                "max_requests_per_endpoint": requests,
                "max_payload_variants": variants,
                "allow_mutation": False,
                "allow_dos": False,
            }
            digest = hashlib.sha256(
                json.dumps(material, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()[:16]
            object.__setattr__(self, "policy_id", f"apol_{digest}")
        else:
            object.__setattr__(self, "policy_id", _text(self.policy_id, 120))

    @property
    def digest(self) -> str:
        payload = json.dumps(
            self.to_dict(include_digest=False),
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    def to_dict(self, *, include_digest: bool = True) -> dict[str, Any]:
        result = {
            "schema_version": "1.0",
            "policy_id": self.policy_id,
            "strength": self.strength,
            "threshold": self.threshold,
            "enabled_categories": list(self.enabled_categories),
            "max_requests_per_endpoint": self.max_requests_per_endpoint,
            "max_payload_variants": self.max_payload_variants,
            "allow_mutation": self.allow_mutation,
            "allow_dos": self.allow_dos,
        }
        if include_digest:
            result["digest"] = self.digest
        return result

    def model_dump(self, *, mode: str = "json") -> dict[str, Any]:
        return self.to_dict()


def load_attack_policy(config: Any = None, scan_context: Any = None) -> AttackPolicyV1:
    """Load and validate an attack policy from config or a nested config map."""

    raw_config = _mapping(config)
    raw = _mapping(raw_config.get("attack_policy")) if "attack_policy" in raw_config else raw_config
    strength = _text(raw.get("strength") or "medium", 30).lower()
    threshold = _text(raw.get("threshold") or "medium", 30).lower()
    if strength not in _VALID_STRENGTHS or threshold not in _VALID_STRENGTHS:
        raise ValueError("attack_policy_strength_or_threshold_invalid")
    categories = _unique(raw.get("enabled_categories") or _DEFAULT_ENABLED_CATEGORIES)
    # A deny list is retained as a deterministic category filter while the
    # public contract remains the planned enabled_categories field.
    disabled = set(_unique(raw.get("disabled_categories") or _DEFAULT_DISABLED_CATEGORIES))
    categories = tuple(item for item in categories if item not in disabled)
    try:
        max_requests = int(raw.get("max_requests_per_endpoint", 20))
    except (TypeError, ValueError):
        max_requests = 20
    try:
        max_variants = int(raw.get("max_payload_variants", 10))
    except (TypeError, ValueError):
        max_variants = 10
    # Never turn a recon config into an active mutation/DoS policy.  The
    # fields are accepted for compatibility and recorded as false.
    return AttackPolicyV1(
        policy_id=_text(raw.get("policy_id"), 120),
        strength=strength,
        threshold=threshold,
        enabled_categories=categories,
        max_requests_per_endpoint=max_requests,
        max_payload_variants=max_variants,
        allow_mutation=False,
        allow_dos=False,
    )


def _category_aliases(category: Any) -> set[str]:
    value = _text(category, 100).lower().replace("-", "_")
    aliases = {value}
    if value in {"dos", "denial_of_service", "load", "flood"}:
        aliases.update({"dos", "denial_of_service"})
    if value in {"credential", "credential_attempt", "auth_attempt"}:
        aliases.update({"credential", "credential_attempt"})
    if value in {"mutation", "state_change", "write"}:
        aliases.update({"mutation", "state_change", "write"})
    return aliases


def allows(policy: AttackPolicyV1, category: str) -> bool:
    """Return whether a category may be scheduled under the policy."""

    if not isinstance(policy, AttackPolicyV1):
        policy = load_attack_policy(policy)
    aliases = _category_aliases(category)
    if aliases & {"dos", "denial_of_service"}:
        return False
    if aliases & {"mutation", "state_change", "write"}:
        return False
    if aliases & {"credential", "credential_attempt"}:
        return False
    enabled = set(policy.enabled_categories)
    if not enabled:
        return False
    if "all" in enabled or aliases & enabled:
        return True
    # Tool adapters frequently use a family name while registry entries use
    # the broader application/injection category.  Keep this mapping narrow
    # and deterministic rather than guessing from arbitrary tool names.
    family_map = {
        "sqli": "injection", "sql_injection": "injection", "xss": "injection",
        "ssrf": "injection", "xxe": "injection", "ssti": "injection",
        "graphql": "application", "api": "application", "ajax": "browser",
        "oob": "injection", "tls": "perimeter", "dns": "perimeter",
    }
    mapped = family_map.get(next(iter(aliases), ""), "")
    return bool(mapped and mapped in enabled)


def budget_for(policy: AttackPolicyV1, tool_name: str) -> int:
    """Return the bounded request budget for a tool/category.

    The strength ceiling is 5/20/50 and the endpoint policy is always the
    tighter bound.  Dangerous families receive zero regardless of strength.
    """

    if not isinstance(policy, AttackPolicyV1):
        policy = load_attack_policy(policy)
    name = _text(tool_name, 200).lower().replace("-", "_")
    category = ""
    for needle, value in (
        (("dos", "flood", "load"), "dos"),
        (("credential", "password", "hydra"), "credential"),
        (("upload", "mutation", "write", "delete", "purchase"), "mutation"),
        (("graphql",), "graphql"),
        (("ssrf", "xxe", "ssti", "sqli", "sql", "xss", "injection"), "injection"),
        (("browser", "ajax", "playwright"), "browser"),
        (("dns", "subdomain", "tls", "ssl", "httpx"), "perimeter"),
    ):
        if any(part in name for part in needle):
            category = value
            break
    if category in {"dos", "credential", "mutation"} or not allows(policy, category or "application"):
        return 0
    return min(_STRENGTH_BUDGETS[policy.strength], policy.max_requests_per_endpoint)


__all__ = ["AttackPolicyV1", "load_attack_policy", "allows", "budget_for"]
