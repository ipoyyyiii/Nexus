"""Read-only provider/role routing registry for Phase 2.

The production model registry remains the source of truth for constructing an
LLM.  This module only loads and validates the small, credential-free matrix
used by the reasoning harness and by routing diagnostics.  It deliberately
does not perform network calls, instantiate a model, or choose a fallback on
behalf of a caller.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

try:
    import yaml  # type: ignore
except Exception:  # pragma: no cover - the application declares PyYAML
    yaml = None


DEFAULT_REGISTRY_PATH = Path(__file__).resolve().parent.parent / "config" / "reasoning_registry.yaml"


class ReasoningRegistryError(ValueError):
    """Raised when a provider/role matrix is malformed."""


def _normalise_roles(value: Any) -> List[str]:
    if not isinstance(value, (list, tuple, set)):
        return []
    return list(dict.fromkeys(str(item).strip().lower() for item in value if str(item).strip()))


def _normalise_temperatures(value: Any) -> Dict[str, float]:
    if not isinstance(value, Mapping):
        return {}
    output: Dict[str, float] = {}
    for role, temperature in value.items():
        try:
            value_float = float(temperature)
        except (TypeError, ValueError):
            raise ReasoningRegistryError(f"invalid_temperature:{role}") from None
        if not 0.0 <= value_float <= 1.0:
            raise ReasoningRegistryError(f"temperature_out_of_range:{role}")
        output[str(role).strip().lower()] = value_float
    return output


def validate_matrix(document: Mapping[str, Any]) -> Dict[str, Any]:
    """Return a normalized copy or raise a useful, fail-closed error."""

    raw_entries = document.get("matrix")
    if not isinstance(raw_entries, list):
        raise ReasoningRegistryError("matrix_must_be_array")

    entries: List[Dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for index, raw in enumerate(raw_entries):
        if not isinstance(raw, Mapping):
            raise ReasoningRegistryError(f"matrix_entry_not_object:{index}")
        provider = str(raw.get("provider") or "").strip().lower()
        model_id = str(raw.get("model_id") or "").strip()
        roles = _normalise_roles(raw.get("roles"))
        if not provider or not model_id or not roles:
            raise ReasoningRegistryError(f"matrix_entry_missing_field:{index}")
        key = (provider, model_id)
        if key in seen:
            raise ReasoningRegistryError(f"duplicate_provider_model:{provider}:{model_id}")
        seen.add(key)
        try:
            timeout = float(raw.get("timeout_seconds", 600))
        except (TypeError, ValueError):
            raise ReasoningRegistryError(f"invalid_timeout:{model_id}") from None
        if not 1.0 <= timeout <= 86_400.0:
            raise ReasoningRegistryError(f"timeout_out_of_range:{model_id}")
        temperatures = _normalise_temperatures(raw.get("temperature", {}))
        unknown_temp_roles = set(temperatures) - set(roles)
        if unknown_temp_roles:
            raise ReasoningRegistryError(
                f"temperature_role_not_advertised:{model_id}:{sorted(unknown_temp_roles)}"
            )
        entries.append({
            "provider": provider,
            "model_id": model_id,
            "roles": roles,
            "temperature": temperatures,
            "timeout_seconds": timeout,
        })

    raw_fallbacks = document.get("fallbacks", [])
    if not isinstance(raw_fallbacks, list):
        raise ReasoningRegistryError("fallbacks_must_be_array")
    fallbacks = list(dict.fromkeys(str(item).strip() for item in raw_fallbacks if str(item).strip()))
    known_models = {entry["model_id"] for entry in entries}
    unknown_fallbacks = [item for item in fallbacks if item not in known_models]
    if unknown_fallbacks:
        raise ReasoningRegistryError(f"unknown_fallback_models:{unknown_fallbacks}")

    return {
        "version": str(document.get("version") or "nexus.reasoning.registry.v1"),
        "matrix": entries,
        "fallbacks": fallbacks,
        "validation": dict(document.get("validation") or {}),
    }


def load_matrix(path: Optional[str | Path] = None) -> Dict[str, Any]:
    """Load the credential-free role matrix without instantiating providers."""

    registry_path = Path(path) if path else DEFAULT_REGISTRY_PATH
    if yaml is None:
        raise ReasoningRegistryError("yaml_dependency_unavailable")
    try:
        document = yaml.safe_load(registry_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ReasoningRegistryError(f"registry_read_failed:{type(exc).__name__}") from exc
    except Exception as exc:
        raise ReasoningRegistryError(f"registry_parse_failed:{type(exc).__name__}") from exc
    if not isinstance(document, Mapping):
        raise ReasoningRegistryError("registry_root_must_be_object")
    return validate_matrix(document)


def entries_for_role(role: str, *, registry: Optional[Mapping[str, Any]] = None) -> List[Dict[str, Any]]:
    role_name = str(role or "").strip().lower()
    if not role_name:
        return []
    matrix = registry or load_matrix()
    return [dict(item) for item in (matrix.get("matrix") or []) if role_name in (item.get("roles") or [])]


def model_supports_role(model_id: str, role: str, *, registry: Optional[Mapping[str, Any]] = None) -> bool:
    candidate = str(model_id or "").strip()
    return any(item.get("model_id") == candidate for item in entries_for_role(role, registry=registry))


__all__ = [
    "DEFAULT_REGISTRY_PATH",
    "ReasoningRegistryError",
    "entries_for_role",
    "load_matrix",
    "model_supports_role",
    "validate_matrix",
]
