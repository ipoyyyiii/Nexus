"""Registered wrapper for deterministic race proof experiments.

The wrapper delegates proof decisions to :class:`DeterministicRaceEngine`.
It is intentionally callback-driven: no credentials, mutations, or target
requests are invented by the AI layer.
"""

from __future__ import annotations

from typing import Any, Callable

from core.race_engine import DeterministicRaceEngine
from core.structured_contract import CandidateFindingV1, ObservationV1, ToolResultV1


def race_condition_prover(
    experiment: Any,
    approved_digest: str,
    baseline_fn: Callable[[int], dict[str, Any]],
    control_fn: Callable[[int], dict[str, Any]],
    mutation_fn: Callable[[int, Any], dict[str, Any]],
    reproduction_fn: Callable[[int], dict[str, Any]],
    cleanup_fn: Callable[[], bool],
    max_concurrency: int = 8,
) -> ToolResultV1:
    """Run an already approved experiment and return typed proof metadata."""

    engine = DeterministicRaceEngine(max_concurrency=max_concurrency)
    evaluation = engine.run(
        experiment,
        approved_digest=approved_digest,
        baseline_fn=baseline_fn,
        control_fn=control_fn,
        mutation_fn=mutation_fn,
        reproduction_fn=reproduction_fn,
        cleanup_fn=cleanup_fn,
    )
    observations: list[ObservationV1] = []
    proof_rows = evaluation.proof_roles or {}
    for role, rows in proof_rows.items():
        for index, row in enumerate(rows or []):
            data = dict(row or {}) if isinstance(row, dict) else {}
            observation_id = f"race_{evaluation.experiment_id}_{role}_{index}"
            observations.append(
                ObservationV1(
                    observation_id=observation_id,
                    role=(role if role in {"baseline", "test", "negative_control", "reproduction"} else "test"),
                    kind="server_state",
                    summary=f"Race {role} sample {index + 1}",
                    target_url=str(getattr(experiment, "target", "") or ""),
                    method=str(getattr(experiment, "method", "POST") or "POST"),
                    status_code=data.get("status_code"),
                    response_time_ms=data.get("elapsed_ms"),
                    metadata={
                        "experiment_id": evaluation.experiment_id,
                        "sample_number": data.get("sample_number", index),
                        "concurrency": data.get("concurrency", 1),
                        "effect_key": str(data.get("effect_key") or "")[:200],
                        "state_digest": str(data.get("state_digest") or "")[:200],
                        "effect_count": data.get("effect_count"),
                        "synchronized": bool(data.get("synchronized")),
                        "clean_context": bool(data.get("clean_context")),
                        "cleanup_verified": bool(data.get("cleanup_verified")),
                    },
                )
            )

    observation_ids = [item.observation_id for item in observations]
    candidate = []
    if evaluation.candidate:
        candidate_data = dict(evaluation.candidate)
        candidate_data.setdefault("target_url", str(getattr(experiment, "target", "") or ""))
        candidate_data["observation_ids"] = observation_ids
        candidate.append(CandidateFindingV1(**candidate_data).ensure_fingerprint())
    return ToolResultV1(
        tool_name="race_condition_prover",
        category="race_condition",
        target=str(getattr(experiment, "target", "") or ""),
        status="succeeded" if evaluation.decision in {"violated", "satisfied"} else "partial",
        summary=evaluation.reason,
        candidate_findings=candidate,
        observations=observations,
        metrics={
            "proof": evaluation.model_dump(),
            "synchronized": evaluation.synchronized,
            "effect_violation": evaluation.effect_violation,
            "reproduced": evaluation.reproduced,
            "cleanup_verified": evaluation.cleanup_verified,
        },
    )


__all__ = ["race_condition_prover"]
