from pathlib import Path

import pytest

from core.reasoning_registry import (
    ReasoningRegistryError,
    entries_for_role,
    load_matrix,
    model_supports_role,
    validate_matrix,
)


def test_configured_reasoning_registry_is_read_only_and_valid():
    registry = load_matrix()
    assert registry["matrix"]
    assert entries_for_role("reasoning", registry=registry)
    assert model_supports_role("qwen3-coder-free", "reasoning", registry=registry)


def test_registry_rejects_unknown_fallback():
    with pytest.raises(ReasoningRegistryError, match="unknown_fallback_models"):
        validate_matrix({
            "matrix": [{
                "provider": "local",
                "model_id": "local-test",
                "roles": ["reasoning"],
                "temperature": {"reasoning": 0.0},
                "timeout_seconds": 60,
            }],
            "fallbacks": ["missing-model"],
        })


def test_registry_rejects_temperature_for_unadvertised_role():
    with pytest.raises(ReasoningRegistryError, match="temperature_role_not_advertised"):
        validate_matrix({
            "matrix": [{
                "provider": "local",
                "model_id": "local-test",
                "roles": ["reasoning"],
                "temperature": {"mentor": 0.2},
                "timeout_seconds": 60,
            }],
            "fallbacks": [],
        })
