"""Phase 2D proof, identity, OOB, race, effect, and retest contracts."""

from datetime import datetime, timedelta, timezone

from core.authorization_contract import IdentityGraphV1, IdentityRelationV1
from core.browser_workflow_contract import BrowserStepV1, BrowserWorkflowV1
from core.business_logic_engine import business_invariant_engine
from core.identity_workflow_matrix import (
    IdentityWorkflowMatrixCoordinator,
    PROOF_ROLES,
)
from core.oob_correlation import (
    build_oob_metadata,
    correlate_interactions,
    correlate_reproduction,
)
from core.proof_pipeline import proof_pipeline
from core.race_engine import DeterministicRaceEngine
from core.execution_contract import RaceExperimentV1
from core.structured_contract import CandidateFindingV1, ObservationV1, ToolResultV1
from tools.race_prover import race_condition_prover


def _graph() -> IdentityGraphV1:
    return IdentityGraphV1(
        session_id="p2d",
        node_ids=["owner", "other", "anonymous"],
        relations=[
            IdentityRelationV1(
                session_id="p2d", subject_id="owner",
                relation="auth_context_for", object_id="ctx-owner",
                status="active",
            ),
            IdentityRelationV1(
                session_id="p2d", subject_id="other",
                relation="auth_context_for", object_id="ctx-other",
                status="active",
            ),
            IdentityRelationV1(
                session_id="p2d", subject_id="anonymous",
                relation="auth_context_for", object_id="ctx-anonymous",
                status="active",
            ),
        ],
    ).ensure_digest()


def _workflow() -> BrowserWorkflowV1:
    return BrowserWorkflowV1(
        session_id="p2d",
        name="same-resource-read",
        origin="http://fixture.local",
        status="published",
        steps=[BrowserStepV1(action="navigate", side_effect_class="read")],
    )


def test_manual_matrix_is_operator_only_and_fail_closed_without_bindings():
    result = IdentityWorkflowMatrixCoordinator.build_manual_matrix(
        _workflow(),
        _graph(),
        owner_identity_id="owner",
        test_identity_ids=["other"],
        negative_control_identity_id="anonymous",
        run_roles={f"run-{role}": role for role in PROOF_ROLES},
    )

    assert result["auto_registration"] is False
    assert result["matrix"].status == "blocked"
    assert result["bindings"]["ready"] is False
    assert result["evidence_gaps"]
    assert all(gap.blocking for gap in result["evidence_gaps"])


def test_manual_matrix_ready_requires_exact_template_resource_and_deny_expectation():
    result = IdentityWorkflowMatrixCoordinator.build_manual_matrix(
        _workflow(),
        _graph(),
        owner_identity_id="owner",
        test_identity_ids=["other"],
        negative_control_identity_id="anonymous",
        template_fingerprints=["template-fp"],
        resource_fingerprints=["resource-fp"],
        expectations=[{
            "subject_identity_id": "other",
            "resource_fingerprint": "resource-fp",
            "expected": "deny",
        }],
        run_roles={f"run-{role}": role for role in PROOF_ROLES},
    )

    assert result["matrix"].status == "ready"
    assert result["bindings"]["ready"] is True
    assert result["bindings"]["template_fingerprint"] == "template-fp"
    assert result["bindings"]["resource_fingerprint"] == "resource-fp"


def test_matrix_run_completion_tracks_actual_runs_not_planned_roles():
    coordinator = IdentityWorkflowMatrixCoordinator()
    matrix = coordinator.plan(
        _workflow(),
        _graph(),
        ["owner", "other"],
        entity_fingerprint="resource-fp",
        run_roles={f"run-{role}": role for role in PROOF_ROLES},
    )
    assert matrix.status == "ready"

    coordinator.add_run(matrix, "run-baseline", "baseline")
    assert matrix.status == "running"
    for role in ("negative_control", "test", "reproduction"):
        coordinator.add_run(matrix, f"run-{role}", role)
    assert matrix.status == "succeeded"
    assert matrix.digest


def test_strict_identity_matrix_requires_negative_control_and_server_state():
    rows = [
        {
            "identity_id": "owner", "auth_context_id": "ctx-owner",
            "role": "baseline", "resource_fingerprint": "resource-fp",
            "semantic_result": "allow", "evidence_ids": ["b"],
            "comparison": {"server_state_digest": "owner-state", "resource_fingerprint": "resource-fp"},
        },
        {
            "identity_id": "anonymous", "auth_context_id": "ctx-anonymous",
            "role": "negative_control", "resource_fingerprint": "resource-fp",
            "semantic_result": "deny", "evidence_ids": ["c"],
            "comparison": {"server_state_digest": "deny-state", "resource_fingerprint": "resource-fp"},
        },
        {
            "identity_id": "other", "auth_context_id": "ctx-other",
            "role": "test", "resource_fingerprint": "resource-fp",
            "semantic_result": "unexpected_allow", "evidence_ids": ["t"],
            "comparison": {"server_state_digest": "private-state", "resource_fingerprint": "resource-fp"},
        },
        {
            "identity_id": "other", "auth_context_id": "ctx-other",
            "role": "reproduction", "resource_fingerprint": "resource-fp",
            "semantic_result": "unexpected_allow", "evidence_ids": ["r"],
            "comparison": {
                "server_state_digest": "private-state-2",
                "resource_fingerprint": "resource-fp",
                "clean_context": True,
            },
        },
    ]
    result = IdentityWorkflowMatrixCoordinator.evaluate_access_matrix(
        rows,
        owner_identity_id="owner",
        resource_fingerprint="resource-fp",
        require_negative_control=True,
    )
    assert result["decision"] == "validated"
    assert result["proof_metadata"]["negative_control_present"] is True


def test_oob_correlation_is_exact_fresh_attributed_and_controlled():
    issued = datetime.now(timezone.utc) - timedelta(minutes=1)
    now = datetime.now(timezone.utc)
    callback = {
        "timestamp": now.isoformat(),
        "request": "GET /ssrf-p2d.example.test/a HTTP/1.1",
    }
    result = correlate_interactions(
        "ssrf-p2d",
        [callback],
        expected_domain="ssrf-p2d.example.test",
        issued_at=issued,
        now=now,
        control_correlation_id="control-p2d",
        control_interactions=[],
    )
    assert result.status == "correlated"
    assert result.fresh_callback_count == 1
    assert result.control_status == "clean"
    assert result.domain_match is True
    metadata = build_oob_metadata(result)
    assert metadata["control_without_callback"] is True
    assert "request" not in metadata


def test_oob_reproduction_rejects_callback_digest_reuse():
    now = datetime.now(timezone.utc)
    callback = {"timestamp": now.isoformat(), "q": "corr-p2d.example.test"}
    original = correlate_interactions(
        "corr-p2d", [callback],
        expected_domain="corr-p2d.example.test", issued_at=now - timedelta(seconds=1), now=now,
    )
    reproduction = correlate_reproduction(
        "corr-p2d", [callback],
        expected_domain="corr-p2d.example.test", issued_at=now - timedelta(seconds=1), now=now,
        original=original,
    )
    assert reproduction.status == "ambiguous"
    assert reproduction.reproduction_status == "reused"


def test_race_evaluation_emits_typed_server_state_proof():
    experiment = RaceExperimentV1(
        session_id="p2d", target="http://fixture.local/order", method="POST",
        mutation_digest="mutation-p2d", cleanup_refs=["cleanup-order"],
        schedule=[2], baseline_samples=1, control_samples=1,
    )
    state = {"count": 0}

    def mutation(_, barrier):
        barrier.wait(timeout=2)
        state["count"] += 1
        return {
            "effect_key": f"effect-{state['count']}",
            "state_digest": f"state-{state['count']}",
            "synchronized": True,
            "observation_ids": [f"t-{state['count']}"],
        }

    result = DeterministicRaceEngine(schedule=(2,)).run(
        experiment,
        approved_digest=DeterministicRaceEngine(schedule=(2,)).approval_digest(experiment),
        baseline_fn=lambda _: {"effect_key": "one", "state_digest": "baseline", "observation_ids": ["b"]},
        control_fn=lambda _: {"effect_key": "one", "state_digest": "control", "observation_ids": ["c"]},
        mutation_fn=mutation,
        reproduction_fn=lambda _: {"effect_key": "reproduced", "state_digest": "repro", "clean_context": True, "observation_ids": ["r"]},
        cleanup_fn=lambda: True,
    )
    assert result.decision == "violated"
    assert result.synchronized is True
    assert result.effect_violation is True
    assert result.reproduced is True
    assert result.clean_reproduction is True
    assert result.candidate["metadata"]["evidence_roles"]["test"] == 2


def test_race_prover_projects_candidate_and_each_proof_role_to_typed_observations():
    experiment = RaceExperimentV1(
        session_id="p2d-wrapper", target="http://fixture.local/order", method="POST",
        mutation_digest="mutation-wrapper", cleanup_refs=["cleanup-order"],
        schedule=[2], baseline_samples=1, control_samples=1,
    )
    state = {"count": 0}

    def mutation(_, barrier):
        barrier.wait(timeout=2)
        state["count"] += 1
        return {
            "effect_key": f"effect-{state['count']}",
            "state_digest": f"state-{state['count']}",
            "synchronized": True,
        }

    approval_engine = DeterministicRaceEngine(max_concurrency=2, schedule=(2,))
    result = race_condition_prover(
        experiment,
        approval_engine.approval_digest(experiment),
        baseline_fn=lambda _: {"effect_key": "baseline", "state_digest": "baseline"},
        control_fn=lambda _: {"effect_key": "control", "state_digest": "control"},
        mutation_fn=mutation,
        reproduction_fn=lambda _: {
            "effect_key": "reproduction",
            "state_digest": "reproduction",
            "clean_context": True,
        },
        cleanup_fn=lambda: True,
        max_concurrency=2,
    )

    assert result.status == "succeeded"
    assert result.candidate_findings
    assert {item.role for item in result.observations} == {
        "baseline", "negative_control", "test", "reproduction",
    }
    observation_ids = {item.observation_id for item in result.observations}
    assert set(result.candidate_findings[0].observation_ids) == observation_ids
    assert result.metrics["proof"]["experiment_id"] == experiment.experiment_id


def test_business_effect_contract_requires_all_typed_roles_and_returns_bundle():
    result = business_invariant_engine.evaluate_effect_contract(
        baseline={"state_digest": "b-state", "evidence_ids": ["b"]},
        control={"state_digest": "c-state", "effect_count": 0, "evidence_ids": ["c"]},
        test={"state_digest": "t-state", "effect_count": 1, "state_changed": True, "evidence_ids": ["t"]},
        reproduction={"state_digest": "r-state", "clean_context": True, "effect_count": 1, "evidence_ids": ["r"]},
        cleanup={"verified": True, "evidence_ids": ["x"]},
    )
    assert result["decision"] == "validated"
    assert set(result["effect_bundle"]) == {"baseline", "negative_control", "test", "reproduction", "cleanup"}
    assert result["missing_roles"] == []
    assert result["contract_digest"]


def test_business_effect_contract_does_not_promote_response_only_signal():
    result = business_invariant_engine.evaluate_effect_contract(
        baseline={"state_digest": "b", "evidence_ids": ["b"]},
        control={"state_digest": "c", "evidence_ids": ["c"]},
        test={"response_fingerprint": "changed", "evidence_ids": ["t"]},
        reproduction={"clean_context": True, "response_fingerprint": "changed", "evidence_ids": ["r"]},
        cleanup={"verified": True, "evidence_ids": ["x"]},
    )
    assert result["decision"] == "inconclusive"
    assert any(not item["passed"] for item in result["checks"] if item["check_id"] == "test_effect_measured")


def test_proof_retest_rejects_multiple_shared_candidates():
    def result(run_id: str) -> ToolResultV1:
        observations = [
            ObservationV1(observation_id=f"{run_id}-b", role="baseline"),
            ObservationV1(observation_id=f"{run_id}-t", role="test"),
            ObservationV1(observation_id=f"{run_id}-c", role="negative_control"),
            ObservationV1(observation_id=f"{run_id}-r", role="reproduction"),
        ]
        return ToolResultV1(
            tool_run_id=run_id,
            tool_name="authorization_replay",
            category="access_control",
            target="https://lab.test/item",
            observations=observations,
            candidate_findings=[
                CandidateFindingV1(
                    candidate_id=f"{run_id}-1", title="one", vuln_type="BOLA/IDOR",
                    target_url="https://lab.test/item", observation_ids=[item.observation_id for item in observations],
                    metadata={"unexpected_allow": True, "deny_expectation": True, "semantic_comparison": True},
                ),
                CandidateFindingV1(
                    candidate_id=f"{run_id}-2", title="two", vuln_type="BOLA/IDOR",
                    target_url="https://lab.test/item/other", observation_ids=[item.observation_id for item in observations],
                    metadata={"unexpected_allow": True, "deny_expectation": True, "semantic_comparison": True},
                ),
            ],
        )

    comparison = proof_pipeline.compare_retest(result("original"), result("retest"))
    assert comparison.status == "inconclusive"
    assert comparison.shared_fingerprint_count == 2
    assert comparison.gates[0].gate_id == "exactly_one_shared_fingerprint"
