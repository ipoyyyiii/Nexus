"""Bounded deterministic race experiment runner.

The engine measures server-side effects and repeatability. Response status or
body length alone can never produce a finding.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional

from core.execution_contract import RaceExperimentV1, stable_digest


@dataclass
class RaceSample:
    role: str
    sample_number: int
    concurrency: int
    status_code: Optional[int] = None
    response_fingerprint: str = ""
    effect_key: str = ""
    elapsed_ms: float = 0.0
    error: str = ""
    observation_ids: List[str] = field(default_factory=list)
    state_digest: str = ""
    effect_count: Optional[int] = None
    synchronized: bool = False
    clean_context: bool = False
    cleanup_verified: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RaceEvaluation:
    decision: str
    reason: str
    baseline: List[RaceSample]
    control: List[RaceSample]
    test: List[RaceSample]
    reproduction: List[RaceSample]
    cleanup_verified: bool
    candidate: Optional[Dict[str, Any]] = None
    schema_version: str = "2.0"
    experiment_id: str = ""
    synchronized: bool = False
    effect_violation: bool = False
    reproduced: bool = False
    clean_reproduction: bool = False
    unique_effect_count: int = 0
    expected_effect_count: int = 0
    proof_roles: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    observation_ids: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def model_dump(self) -> Dict[str, Any]:
        """Return a JSON-safe proof envelope without requiring Pydantic."""
        def sample(row: RaceSample) -> Dict[str, Any]:
            return {
                "role": row.role,
                "sample_number": row.sample_number,
                "concurrency": row.concurrency,
                "status_code": row.status_code,
                "response_fingerprint": row.response_fingerprint,
                "effect_key": row.effect_key,
                "elapsed_ms": row.elapsed_ms,
                "error": row.error,
                "observation_ids": list(row.observation_ids),
                "state_digest": row.state_digest,
                "effect_count": row.effect_count,
                "synchronized": row.synchronized,
                "clean_context": row.clean_context,
                "cleanup_verified": row.cleanup_verified,
                "metadata": dict(row.metadata),
            }
        return {
            "schema_version": self.schema_version,
            "experiment_id": self.experiment_id,
            "decision": self.decision,
            "reason": self.reason,
            "baseline": [sample(item) for item in self.baseline],
            "negative_control": [sample(item) for item in self.control],
            "test": [sample(item) for item in self.test],
            "reproduction": [sample(item) for item in self.reproduction],
            "cleanup_verified": self.cleanup_verified,
            "synchronized": self.synchronized,
            "effect_violation": self.effect_violation,
            "reproduced": self.reproduced,
            "clean_reproduction": self.clean_reproduction,
            "unique_effect_count": self.unique_effect_count,
            "expected_effect_count": self.expected_effect_count,
            "proof_roles": self.proof_roles,
            "observation_ids": list(self.observation_ids),
            "metadata": dict(self.metadata),
            "candidate": self.candidate,
        }


class RaceExperimentError(RuntimeError):
    pass


class DeterministicRaceEngine:
    def __init__(self, max_concurrency: int = 8, schedule: Iterable[int] = (2, 4, 8)):
        self.max_concurrency = max(1, min(8, int(max_concurrency)))
        self.schedule = sorted({max(1, min(self.max_concurrency, int(value))) for value in schedule})

    @staticmethod
    def approval_digest(experiment: RaceExperimentV1) -> str:
        return stable_digest({
            "experiment_id": experiment.experiment_id,
            "target": experiment.target,
            "method": experiment.method,
            "template": experiment.request_template_id,
            "workflow": experiment.workflow_id,
            "identity": experiment.identity_id,
            "invariant": experiment.invariant_id,
            "mutation_digest": experiment.mutation_digest,
            "schedule": experiment.schedule,
            "cleanup_refs": experiment.cleanup_refs,
        }, 40)

    def run(
        self,
        experiment: RaceExperimentV1,
        *,
        approved_digest: str,
        baseline_fn: Callable[[int], Dict[str, Any]],
        control_fn: Callable[[int], Dict[str, Any]],
        mutation_fn: Callable[[int, threading.Barrier], Dict[str, Any]],
        reproduction_fn: Callable[[int], Dict[str, Any]],
        cleanup_fn: Callable[[], bool],
    ) -> RaceEvaluation:
        if approved_digest != self.approval_digest(experiment):
            raise RaceExperimentError("Exact race experiment approval is required.")
        if not experiment.cleanup_refs:
            raise RaceExperimentError("Race experiment requires a registered cleanup plan.")
        baseline = self._sequential("baseline", experiment.baseline_samples, 1, baseline_fn)
        control = self._sequential("negative_control", experiment.control_samples, 1, control_fn)
        if not baseline or not control:
            return RaceEvaluation(
                "inconclusive", "Baseline and negative control are required.",
                baseline, control, [], [], False,
                experiment_id=experiment.experiment_id,
                proof_roles=self._proof_roles(baseline, control, [], []),
                observation_ids=self._observation_ids(baseline, control, [], []),
            )

        if any(item.error for item in baseline + control):
            return RaceEvaluation(
                "inconclusive", "Baseline or negative control failed; no race signal is inferred.",
                baseline, control, [], [], False,
                experiment_id=experiment.experiment_id,
                proof_roles=self._proof_roles(baseline, control, [], []),
                observation_ids=self._observation_ids(baseline, control, [], []),
                metadata={"baseline_failed": True, "control_failed": True},
            )

        test: List[RaceSample] = []
        schedule = sorted({
            max(1, min(self.max_concurrency, int(value)))
            for value in (experiment.schedule or self.schedule)
        }) or list(self.schedule)
        for concurrency in schedule:
            test.extend(self._burst("test", concurrency, mutation_fn))
            if self._effect_count(test) > self._effect_count(control) + 1:
                break

        reproduction = self._sequential("reproduction", 1, 1, reproduction_fn)
        try:
            cleanup_verified = bool(cleanup_fn())
        except Exception:
            cleanup_verified = False
        expected = self._effect_count(control)
        observed = self._effect_count(test)
        control_keys = {
            self._effect_identity(sample)
            for sample in control
            if self._effect_identity(sample)
        }
        reproduced = bool(reproduction) and not any(sample.error for sample in reproduction) and any(
            self._effect_identity(sample) and self._effect_identity(sample) not in control_keys
            for sample in reproduction
        )
        synchronized = bool(test) and not any(
            sample.error or not sample.synchronized
            for sample in test
        )
        effect_violation = observed > expected
        clean_reproduction = reproduced and all(
            sample.clean_context is not False for sample in reproduction
        )
        violated = effect_violation and synchronized and reproduced and cleanup_verified
        proof_roles = self._proof_roles(baseline, control, test, reproduction)
        observation_ids = self._observation_ids(baseline, control, test, reproduction)
        metadata = {
            "synchronized": synchronized,
            "unique_effect_count": observed,
            "expected_effect_count": expected,
            "effect_violation": effect_violation,
            "reproduced": reproduced,
            "clean_reproduction": clean_reproduction,
            "cleanup_verified": cleanup_verified,
            "schedule": schedule,
            "max_concurrency": self.max_concurrency,
            "evidence_roles": {key: len(value) for key, value in proof_roles.items()},
        }
        if violated:
            candidate = {
                "title": "Concurrent operation produced more server-side effects than the control",
                "vuln_type": "race_condition",
                "status": "suspected",
                "metadata": {
                    "policy_id": "race_condition.v1",
                    "baseline_samples": len(baseline),
                    "control_samples": len(control),
                    "test_samples": len(test),
                    "reproduction_samples": len(reproduction),
                    "control_effects": expected,
                    "test_effects": observed,
                    "synchronized": synchronized,
                    "unique_effect_count": observed,
                    "expected_effect_count": expected,
                    "effect_violation": effect_violation,
                    "reproduced": reproduced,
                    "clean_reproduction": clean_reproduction,
                    "cleanup_verified": cleanup_verified,
                    "evidence_roles": {key: len(value) for key, value in proof_roles.items()},
                    "observation_ids": observation_ids,
                },
                "observation_ids": observation_ids,
            }
            return RaceEvaluation(
                "violated", "Concurrent server-side effect was reproduced and cleanup verified.",
                baseline, control, test, reproduction, cleanup_verified, candidate,
                experiment_id=experiment.experiment_id,
                synchronized=synchronized,
                effect_violation=effect_violation,
                reproduced=reproduced,
                clean_reproduction=clean_reproduction,
                unique_effect_count=observed,
                expected_effect_count=expected,
                proof_roles=proof_roles,
                observation_ids=observation_ids,
                metadata=metadata,
            )
        reason = "Race signal was not reproduced, control was missing, or cleanup failed."
        return RaceEvaluation(
            "satisfied" if cleanup_verified and not effect_violation else "inconclusive",
            reason, baseline, control, test, reproduction, cleanup_verified,
            experiment_id=experiment.experiment_id,
            synchronized=synchronized,
            effect_violation=effect_violation,
            reproduced=reproduced,
            clean_reproduction=clean_reproduction,
            unique_effect_count=observed,
            expected_effect_count=expected,
            proof_roles=proof_roles,
            observation_ids=observation_ids,
            metadata=metadata,
        )

    @staticmethod
    def _sequential(role: str, count: int, concurrency: int, fn: Callable[[int], Dict[str, Any]]) -> List[RaceSample]:
        samples: List[RaceSample] = []
        for index in range(max(0, count)):
            samples.append(DeterministicRaceEngine._sample(role, index, concurrency, fn, index))
        return samples

    @staticmethod
    def _burst(role: str, concurrency: int, fn: Callable[[int, threading.Barrier], Dict[str, Any]]) -> List[RaceSample]:
        barrier = threading.Barrier(concurrency)
        samples: List[RaceSample] = []
        with ThreadPoolExecutor(max_workers=concurrency, thread_name_prefix="nexus-race") as pool:
            futures = [pool.submit(fn, index, barrier) for index in range(concurrency)]
            for index, future in enumerate(as_completed(futures)):
                try:
                    data = future.result() or {}
                    samples.append(DeterministicRaceEngine._from_data(role, index, concurrency, data))
                except Exception as exc:
                    samples.append(RaceSample(role, index, concurrency, error=type(exc).__name__))
        return samples

    @staticmethod
    def _sample(role: str, index: int, concurrency: int, fn: Callable[[int], Dict[str, Any]], arg: int) -> RaceSample:
        started = time.monotonic()
        try:
            return DeterministicRaceEngine._from_data(role, index, concurrency, fn(arg), elapsed_ms=(time.monotonic() - started) * 1000)
        except Exception as exc:
            return RaceSample(role, index, concurrency, elapsed_ms=(time.monotonic() - started) * 1000, error=type(exc).__name__)

    @staticmethod
    def _from_data(role: str, index: int, concurrency: int, data: Optional[Dict[str, Any]], elapsed_ms: float = 0.0) -> RaceSample:
        data = data or {}
        metadata = dict(data.get("metadata") or {})
        effect_key = str(
            data.get("effect_key")
            or data.get("effect_id")
            or data.get("server_effect_digest")
            or ""
        )
        state_digest = str(data.get("state_digest") or data.get("server_state_digest") or "")
        return RaceSample(
            role=role, sample_number=index, concurrency=concurrency,
            status_code=data.get("status_code"),
            response_fingerprint=str(data.get("response_fingerprint", "")),
            effect_key=effect_key,
            elapsed_ms=float(data.get("elapsed_ms", elapsed_ms) or 0),
            observation_ids=list(data.get("observation_ids", []) or []),
            state_digest=state_digest,
            effect_count=(int(data["effect_count"]) if isinstance(data.get("effect_count"), (int, float)) else None),
            synchronized=bool(data.get("synchronized", role == "test")),
            clean_context=bool(data.get("clean_context", role == "reproduction")),
            cleanup_verified=bool(data.get("cleanup_verified", False)),
            metadata=metadata,
        )

    @staticmethod
    def _effect_count(samples: List[RaceSample]) -> int:
        identities = {
            DeterministicRaceEngine._effect_identity(sample)
            for sample in samples
            if DeterministicRaceEngine._effect_identity(sample)
        }
        if identities:
            return len(identities)
        explicit = [sample.effect_count for sample in samples if sample.effect_count is not None]
        return max(explicit) if explicit else 0

    @staticmethod
    def _effect_identity(sample: RaceSample) -> str:
        return sample.effect_key or sample.state_digest

    @staticmethod
    def _proof_roles(
        baseline: List[RaceSample],
        control: List[RaceSample],
        test: List[RaceSample],
        reproduction: List[RaceSample],
    ) -> Dict[str, List[Dict[str, Any]]]:
        def serialise(item: RaceSample) -> Dict[str, Any]:
            return {
                "role": item.role,
                "sample_number": item.sample_number,
                "concurrency": item.concurrency,
                "state_digest": item.state_digest,
                "effect_key": item.effect_key,
                "effect_count": item.effect_count,
                "synchronized": item.synchronized,
                "clean_context": item.clean_context,
                "cleanup_verified": item.cleanup_verified,
                "observation_ids": list(item.observation_ids),
                "error": item.error,
            }
        return {
            "baseline": [serialise(item) for item in baseline],
            "negative_control": [serialise(item) for item in control],
            "test": [serialise(item) for item in test],
            "reproduction": [serialise(item) for item in reproduction],
        }

    @staticmethod
    def _observation_ids(*groups: List[RaceSample]) -> List[str]:
        return sorted({
            str(observation_id)
            for group in groups
            for sample in group
            for observation_id in sample.observation_ids
            if observation_id
        })

    @staticmethod
    def proof_metadata(evaluation: RaceEvaluation) -> Dict[str, Any]:
        """Return only typed race fields suitable for candidate metadata."""
        return {
            "schema_version": evaluation.schema_version,
            "experiment_id": evaluation.experiment_id,
            "synchronized": evaluation.synchronized,
            "unique_effect_count": evaluation.unique_effect_count,
            "expected_effect_count": evaluation.expected_effect_count,
            "effect_violation": evaluation.effect_violation,
            "reproduced": evaluation.reproduced,
            "clean_reproduction": evaluation.clean_reproduction,
            "cleanup_verified": evaluation.cleanup_verified,
            "evidence_roles": {
                role: [
                    observation_id
                    for row in rows
                    for observation_id in row.get("observation_ids", [])
                    if observation_id
                ]
                for role, rows in evaluation.proof_roles.items()
            },
        }
