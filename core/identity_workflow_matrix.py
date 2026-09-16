"""Session-local orchestration for browser runs across explicit identities.

This is the only new Stage 10 service module: contracts and execution remain
in the existing authorization/browser modules.  The coordinator plans a
matrix and never bypasses approval or directly executes a browser action.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from core.browser_workflow_contract import BrowserWorkflowV1, WorkflowRunMatrixV1
from core.authorization_contract import (
    AuthSurfaceObservationV1,
    IdentityGraphV1,
    IdentityWorkflowIntelligenceV1,
    SessionTransitionV1,
    WorkflowPrerequisiteV1,
)
from core.structured_contract import EvidenceGapV1


PROOF_ROLES: Tuple[str, ...] = (
    "baseline",
    "negative_control",
    "test",
    "reproduction",
)


class IdentityWorkflowMatrixCoordinator:
    def __init__(self, workflow_repository: Any = None):
        self.workflow_repository = workflow_repository

    @staticmethod
    def _active_auth_contexts(graph: IdentityGraphV1) -> Dict[str, str]:
        return {
            relation.subject_id: relation.object_id
            for relation in graph.relations
            if relation.relation == "auth_context_for"
            and relation.status == "active"
            and relation.object_id
        }

    @staticmethod
    def _active_auth_context_lists(graph: IdentityGraphV1) -> Dict[str, List[str]]:
        result: Dict[str, List[str]] = {}
        for relation in graph.relations:
            if (
                relation.relation == "auth_context_for"
                and relation.status == "active"
                and relation.object_id
            ):
                result.setdefault(relation.subject_id, []).append(relation.object_id)
        return {key: sorted(set(value)) for key, value in result.items()}

    @staticmethod
    def _role_gaps(run_roles: Dict[str, str], required_roles: Sequence[str]) -> List[str]:
        values = list(run_roles.values())
        gaps: List[str] = []
        for role in required_roles:
            count = values.count(role)
            if count == 0:
                gaps.append(f"run_role_missing:{role}")
            elif count > 1:
                gaps.append(f"run_role_duplicate:{role}")
        allowed = set(required_roles)
        gaps.extend(
            f"run_role_unexpected:{role}"
            for role in values
            if role not in allowed
        )
        return sorted(set(gaps))

    def plan(
        self,
        workflow: BrowserWorkflowV1,
        graph: IdentityGraphV1,
        identity_ids: Iterable[str],
        *,
        entity_fingerprint: str = "",
        run_roles: Optional[Dict[str, str]] = None,
        cleanup_required: Optional[bool] = None,
    ) -> WorkflowRunMatrixV1:
        identities = sorted(set(str(item) for item in identity_ids if item))
        auth = self._active_auth_contexts(graph)
        auth_lists = self._active_auth_context_lists(graph)
        missing: List[str] = []
        if workflow.status != "published":
            missing.append("published_workflow_required")
        if graph.session_id != workflow.session_id:
            missing.append("session_graph_mismatch")
        if len(identities) < 2:
            missing.append("two_isolated_identities_required")
        for identity_id in identities:
            if identity_id not in graph.node_ids:
                missing.append(f"identity_missing:{identity_id}")
            if identity_id not in auth:
                missing.append(f"active_auth_context_missing:{identity_id}")
            elif len(auth_lists.get(identity_id, [])) != 1:
                missing.append(f"exactly_one_active_auth_context_required:{identity_id}")
        roles = dict(run_roles or {})
        required_roles = set(PROOF_ROLES)
        if workflow.has_mutations():
            required_roles.add("cleanup")
        missing.extend(self._role_gaps(roles, sorted(required_roles)))
        cleanup = workflow.has_mutations() if cleanup_required is None else bool(cleanup_required)
        if cleanup and not workflow.has_cleanup():
            missing.append("cleanup_workflow_required")
        if entity_fingerprint == "" and workflow.has_mutations():
            missing.append("entity_fingerprint_required_for_mutation")
        status = "ready" if not missing else "blocked"
        matrix = WorkflowRunMatrixV1(
            session_id=workflow.session_id,
            workflow_id=workflow.workflow_id,
            workflow_version=workflow.version,
            graph_id=graph.graph_id,
            entity_fingerprint=entity_fingerprint,
            run_roles=roles,
            identity_ids=identities,
            auth_context_ids=sorted(set(auth.values())),
            required_roles=sorted(required_roles),
            cleanup_required=cleanup,
            status=status,
            missing_requirements=sorted(set(missing)),
        )
        return matrix.ensure_digest()

    @staticmethod
    def add_run(matrix: WorkflowRunMatrixV1, run_id: str, role: str, cleanup_verified: bool = False) -> WorkflowRunMatrixV1:
        if role not in matrix.required_roles:
            matrix.missing_requirements.append(f"unexpected_run_role:{role}")
        elif role in matrix.run_roles.values() and run_id not in matrix.run_roles:
            matrix.missing_requirements.append(f"run_role_duplicate:{role}")
        if run_id:
            matrix.run_roles.setdefault(run_id, role)
        if run_id and run_id not in matrix.run_ids:
            matrix.run_ids.append(run_id)
        if cleanup_verified:
            matrix.cleanup_verified = True
        if matrix.status not in {"failed", "blocked"}:
            completed_roles = {
                matrix.run_roles.get(item)
                for item in matrix.run_ids
                if matrix.run_roles.get(item)
            }
            required_run_count = len(set(matrix.required_roles))
            matrix.status = (
                "succeeded"
                if completed_roles >= set(matrix.required_roles)
                and (not matrix.cleanup_required or matrix.cleanup_verified)
                else "running"
            )
        matrix.digest = ""
        matrix.ensure_digest()
        return matrix

    @staticmethod
    def can_dispatch(matrix: WorkflowRunMatrixV1, *, mutation: bool = False, approved: bool = False) -> tuple[bool, str]:
        if matrix.status != "ready" and not (matrix.status == "running" and not mutation):
            return False, "Workflow identity matrix is not ready: " + ", ".join(matrix.missing_requirements)
        if mutation and not approved:
            return False, "Mutation requires exact approval bound to the matrix."
        if matrix.cleanup_required and not matrix.entity_fingerprint:
            return False, "Mutation matrix requires an entity fingerprint and cleanup target."
        return True, "Matrix dispatch permitted by deterministic preconditions."

    @staticmethod
    def evidence_gaps(
        matrix: WorkflowRunMatrixV1,
        *,
        hypothesis_id: str = "",
    ) -> List[EvidenceGapV1]:
        """Project matrix blockers into the shared blocking-gap contract.

        No identity or credential is created here.  The projection is only a
        durable, redacted explanation for why a replay cannot be dispatched.
        """
        gaps: List[EvidenceGapV1] = []
        for missing in sorted(set(matrix.missing_requirements)):
            if "identity" in missing or "auth_context" in missing:
                gap_type = "identity"
                role = "identity"
            elif "negative_control" in missing:
                gap_type = "negative_control"
                role = "negative_control"
            elif "reproduction" in missing:
                gap_type = "reproduction"
                role = "reproduction"
            elif "cleanup" in missing:
                gap_type = "cleanup"
                role = "cleanup"
            else:
                gap_type = "scope"
                role = ""
            gaps.append(EvidenceGapV1(
                session_id=matrix.session_id,
                hypothesis_id=hypothesis_id,
                gap_type=gap_type,
                description=f"Identity workflow matrix is blocked: {missing}.",
                required_role=role,
                blocking=True,
                metadata={
                    "matrix_id": matrix.matrix_id,
                    "graph_id": matrix.graph_id,
                    "workflow_id": matrix.workflow_id,
                },
            ))
        return gaps

    @staticmethod
    def _authorization_bindings(
        *,
        template_fingerprints: Iterable[str],
        resource_fingerprints: Iterable[str],
        owner_identity_id: str,
        test_identity_ids: Iterable[str],
        auth_contexts: Dict[str, str],
        expectations: Iterable[Dict[str, Any]] = (),
    ) -> Dict[str, Any]:
        """Build the exact-one binding set required for a differential replay."""
        templates = sorted({str(item) for item in template_fingerprints if item})
        resources = sorted({str(item) for item in resource_fingerprints if item})
        tests = sorted({str(item) for item in test_identity_ids if item})
        contexts = {str(key): str(value) for key, value in (auth_contexts or {}).items() if key and value}
        missing: List[str] = []
        if len(templates) != 1:
            missing.append("exactly_one_request_template_required")
        if len(resources) != 1:
            missing.append("exactly_one_resource_required")
        if not owner_identity_id:
            missing.append("owner_identity_required")
        if not tests:
            missing.append("missing_test_identity")
        selected = [owner_identity_id, *tests]
        missing.extend(f"missing_auth_context:{item}" for item in selected if not contexts.get(item))
        expectation_rows = [dict(item) for item in expectations or []]
        deny_for_tests = {
            str(item.get("subject_identity_id"))
            for item in expectation_rows
            if item.get("expected") == "deny"
            and str(item.get("resource_fingerprint", "")) in resources
        }
        if not (deny_for_tests & set(tests)):
            missing.append("missing_deny_expectation")
        return {
            "ready": not missing,
            "template_fingerprint": templates[0] if len(templates) == 1 else "",
            "resource_fingerprint": resources[0] if len(resources) == 1 else "",
            "owner_identity_id": owner_identity_id,
            "test_identity_ids": tests,
            "auth_contexts": {item: contexts.get(item, "") for item in selected},
            "deny_expectation_identity_ids": sorted(deny_for_tests),
            "missing_requirements": sorted(set(missing)),
        }

    @classmethod
    def build_manual_matrix(
        cls,
        workflow: BrowserWorkflowV1,
        graph: IdentityGraphV1,
        *,
        owner_identity_id: str,
        test_identity_ids: Iterable[str],
        negative_control_identity_id: str = "",
        entity_fingerprint: str = "",
        template_fingerprints: Iterable[str] = (),
        resource_fingerprints: Iterable[str] = (),
        expectations: Iterable[Dict[str, Any]] = (),
        run_roles: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Create an operator-supplied matrix without registering identities.

        This is intentionally a manual boundary: the coordinator consumes IDs
        and redacted expectations supplied by the operator, but never creates
        accounts, auth contexts, credentials, or target fixtures.
        """
        test_ids = list(test_identity_ids)
        selected = [owner_identity_id, *test_ids]
        if negative_control_identity_id:
            selected.append(negative_control_identity_id)
        matrix = cls().plan(
            workflow,
            graph,
            selected,
            entity_fingerprint=entity_fingerprint,
            run_roles=run_roles or {},
            cleanup_required=workflow.has_mutations(),
        )
        bindings = cls._authorization_bindings(
            template_fingerprints=template_fingerprints,
            resource_fingerprints=resource_fingerprints,
            owner_identity_id=owner_identity_id,
            test_identity_ids=test_ids,
            auth_contexts=cls._active_auth_contexts(graph),
            expectations=expectations,
        )
        matrix.missing_requirements = sorted(set(matrix.missing_requirements + bindings["missing_requirements"]))
        matrix.status = "ready" if not matrix.missing_requirements else "blocked"
        matrix.digest = ""
        matrix.ensure_digest()
        return {
            "matrix": matrix,
            "bindings": bindings,
            "negative_control_identity_id": negative_control_identity_id,
            "evidence_gaps": cls.evidence_gaps(matrix),
            "auto_registration": False,
        }

    # Public aliases make the manual/operator boundary discoverable without
    # coupling callers to the private implementation name used by the loop.
    plan_authorization_matrix = build_manual_matrix
    manual_operator_matrix = build_manual_matrix

    @staticmethod
    def evaluate_access_matrix(
        attempts: Iterable[Dict[str, Any]],
        *,
        owner_identity_id: str,
        resource_fingerprint: str,
        require_clean_reproduction: bool = True,
        require_cleanup: bool = False,
        require_negative_control: bool = False,
    ) -> Dict[str, Any]:
        """Compare isolated identities against one server-side resource.

        Response status/length is not enough. Callers must provide semantic
        access and a server-side state comparison for the same resource. The
        input is already-redacted attempt metadata; raw credentials never enter
        this boundary.
        """
        rows = [dict(item) for item in attempts or []]
        evidence: List[str] = []
        checks: List[Dict[str, Any]] = []

        def add(check_id: str, passed: bool, reason: str, *items: Dict[str, Any]) -> None:
            ids: List[str] = []
            for item in items:
                ids.extend(str(value) for value in item.get("evidence_ids", []) if value)
            evidence.extend(ids)
            checks.append({
                "check_id": check_id,
                "passed": bool(passed),
                "reason": reason,
                "evidence_ids": sorted(set(ids)),
            })

        role_rows: Dict[str, List[Dict[str, Any]]] = {}
        for row in rows:
            role_rows.setdefault(str(row.get("role", "")), []).append(row)
        identities = {str(item.get("identity_id", "")) for item in rows if item.get("identity_id")}
        contexts = {str(item.get("auth_context_id", "")) for item in rows if item.get("auth_context_id")}
        add("two_identities", len(identities) >= 2, "Owner and non-owner identities are required.", *rows)
        add("isolated_auth_contexts", len(contexts) >= 2, "Each identity must use an explicit isolated auth context.", *rows)
        same_resource = bool(rows) and all(
            str(item.get("resource_fingerprint", "")) == str(resource_fingerprint) for item in rows
        )
        add("same_resource", same_resource, "All attempts must address the same server-side resource fingerprint.", *rows)

        owner = next((item for item in role_rows.get("baseline", []) if item.get("identity_id") == owner_identity_id), None)
        non_owner_rows = [item for item in rows if item.get("identity_id") and item.get("identity_id") != owner_identity_id]
        owner_allow = bool(owner and owner.get("semantic_result") in {"allow", "unexpected_allow"})
        add("owner_baseline", owner_allow, "Owner baseline must establish expected resource access.", *( [owner] if owner else [] ))

        test_row = next((item for item in role_rows.get("test", []) if item.get("identity_id") != owner_identity_id), None)
        non_owner_result = str((test_row or {}).get("semantic_result", "unknown"))
        comparison = (test_row or {}).get("comparison") or {}
        semantic_comparison = bool(
            test_row
            and non_owner_result in {"deny", "allow", "unexpected_allow"}
            and comparison.get("server_state_digest")
            and comparison.get("resource_fingerprint") == resource_fingerprint
        )
        add("semantic_state_comparison", semantic_comparison, "Authorization must use server-side state for the same resource.", *( [test_row] if test_row else [] ))

        control = next((item for item in role_rows.get("negative_control", []) if item.get("identity_id") != owner_identity_id), None)
        if require_negative_control or control:
            control_ok = bool(
                control
                and str(control.get("semantic_result", "")) == "deny"
                and (control.get("comparison") or {}).get("resource_fingerprint") == resource_fingerprint
            )
            add("negative_control", control_ok, "An explicit non-owner negative control with a deny expectation is required.", *( [control] if control else [] ))

        reproduction = next((item for item in role_rows.get("reproduction", []) if item.get("identity_id") != owner_identity_id), None)
        reproduction_comparison = (reproduction or {}).get("comparison") or {}
        reproduction_ok = bool(
            reproduction
            and reproduction.get("semantic_result") in {"deny", "allow", "unexpected_allow"}
            and reproduction_comparison.get("server_state_digest")
            and reproduction_comparison.get("resource_fingerprint") == resource_fingerprint
            and (not require_clean_reproduction or reproduction_comparison.get("clean_context"))
        )
        add("clean_reproduction", reproduction_ok, "Non-owner behavior must reproduce from a clean context.", *( [reproduction] if reproduction else [] ))

        cleanup_ok = True
        if require_cleanup:
            cleanup_ok = bool((reproduction_comparison or comparison).get("cleanup_verified"))
            add("cleanup_verified", cleanup_ok, "Mutation authorization tests require verified cleanup.", *( [reproduction or test_row] if (reproduction or test_row) else [] ))

        complete = all(item["passed"] for item in checks)
        unauthorized_allow = non_owner_result in {"allow", "unexpected_allow"}
        if complete and unauthorized_allow:
            decision = "validated"
            reason = "Non-owner access to the same resource was semantically observed and reproduced."
        elif complete and non_owner_result == "deny":
            decision = "disproven"
            reason = "Non-owner access was denied for the same resource under the tested control."
        else:
            decision = "inconclusive"
            reason = "Identity/access comparison is incomplete; no authorization conclusion is made."
        return {
            "decision": decision,
            "checks": checks,
            "evidence_ids": sorted(set(evidence)),
            "reason": reason,
            "identity_count": len(identities),
            "auth_context_count": len(contexts),
            "evidence_roles": {
                role: sorted({
                    str(evidence_id)
                    for item in role_rows.get(role, [])
                    for evidence_id in item.get("evidence_ids", [])
                    if evidence_id
                })
                for role in PROOF_ROLES
            },
            "proof_metadata": {
                "owner_identity_id": owner_identity_id,
                "resource_fingerprint": resource_fingerprint,
                "unexpected_allow": unauthorized_allow,
                "negative_control_required": require_negative_control or bool(control),
                "negative_control_present": bool(control),
                "clean_reproduction": reproduction_ok,
            },
        }

    @staticmethod
    def compile_intelligence(
        session_id: str,
        graph: IdentityGraphV1,
        auth_surfaces: Iterable[AuthSurfaceObservationV1 | Dict[str, Any]] = (),
        transitions: Iterable[SessionTransitionV1 | Dict[str, Any]] = (),
        workflows: Iterable[BrowserWorkflowV1 | Dict[str, Any]] = (),
        prerequisites: Iterable[WorkflowPrerequisiteV1 | Dict[str, Any]] = (),
    ) -> Dict[str, Any]:
        """Join identity, auth lifecycle, and workflow requirements.

        The compiler only produces a planning matrix. It does not infer that
        a role owns an object, that a login succeeded, or that an action is a
        vulnerability. Those claims still require evidence and validators.
        """
        def row(item: Any) -> Dict[str, Any]:
            return item.model_dump(mode="json") if hasattr(item, "model_dump") else dict(item or {})

        surfaces = [row(item) for item in auth_surfaces]
        lifecycle = [row(item) for item in transitions]
        workflow_rows = [row(item) for item in workflows]
        prereq_rows = [row(item) for item in prerequisites]
        identity_ids = sorted(set(graph.node_ids))
        auth_context_ids = sorted({
            str(item.object_id)
            for item in graph.relations
            if item.relation == "auth_context_for" and item.status == "active"
            and item.object_id
        })
        gaps = list(graph.gaps)
        contradictions: List[str] = []
        if not identity_ids:
            gaps.append("identity_graph_empty")
        if not auth_context_ids and surfaces:
            gaps.append("auth_context_not_bound_to_identity")
        if any(item.get("status") == "inconclusive" for item in surfaces):
            gaps.append("auth_surface_ambiguous")
        if any(item.get("event") == "login" for item in surfaces) and not lifecycle:
            gaps.append("session_transition_not_observed")
        for workflow in workflow_rows:
            wid = str(workflow.get("workflow_id", ""))
            if workflow.get("status") != "published":
                gaps.append(f"workflow_not_published:{wid}")
            if workflow.get("workflow_class") in {"authentication", "role_change", "approval"} and not workflow.get("identity_requirements"):
                gaps.append(f"workflow_identity_requirement_missing:{wid}")
            if workflow.get("mutating") and not workflow.get("cleanup_step_ids"):
                gaps.append(f"workflow_cleanup_missing:{wid}")
        for item in prereq_rows:
            if item.get("status") in {"missing", "inconclusive", "stale"} and item.get("required", True):
                gaps.append(f"prerequisite_{item.get('status')}:{item.get('kind')}:{item.get('reference_id', '')}")
        event_pairs = {(item.get("identity_id", ""), item.get("event", ""), item.get("after_status", "")) for item in lifecycle}
        if any(event == "logout" and after == "active" for _, event, after in event_pairs):
            contradictions.append("logout_active_state_conflict")
        workflow_ids = sorted({str(item.get("workflow_id", "")) for item in workflow_rows if item.get("workflow_id")})
        prereq_ids = sorted({str(item.get("prerequisite_id", "")) for item in prereq_rows if item.get("prerequisite_id")})
        intelligence = IdentityWorkflowIntelligenceV1(
            session_id=session_id,
            graph_id=graph.graph_id,
            graph_version=graph.version,
            auth_surface_ids=sorted({str(item.get("observation_id", "")) for item in surfaces if item.get("observation_id")}),
            transition_ids=sorted({str(item.get("transition_id", "")) for item in lifecycle if item.get("transition_id")}),
            workflow_ids=workflow_ids,
            prerequisite_ids=prereq_ids,
            identity_ids=identity_ids,
            auth_context_ids=auth_context_ids,
            trust_boundary_ids=sorted({str(item.object_id) for item in graph.relations if item.relation == "trust_boundary_for"}),
            gaps=sorted(set(item for item in gaps if item)),
            contradictions=sorted(set(contradictions)),
            status="inconclusive" if gaps or contradictions else "current",
        ).ensure_digest()
        matrix_rows = []
        for identity_id in identity_ids:
            relation = next((item for item in graph.relations if item.subject_id == identity_id and item.relation == "auth_context_for"), None)
            matrix_rows.append({
                "identity_id": identity_id,
                "auth_context_id": relation.object_id if relation else "",
                "role": next((item.object_id for item in graph.relations if item.subject_id == identity_id and item.relation == "role_of"), ""),
                "tenant": next((item.object_id for item in graph.relations if item.subject_id == identity_id and item.relation == "member_of_tenant"), ""),
                "isolated": bool(relation and relation.status == "active"),
                "workflow_ids": workflow_ids,
            })
        return {
            "intelligence": intelligence.model_dump(mode="json"),
            "identity_session_matrix": matrix_rows,
            "auth_surfaces": surfaces,
            "session_transitions": lifecycle,
            "workflows": workflow_rows,
            "prerequisites": prereq_rows,
            "gaps": intelligence.gaps,
            "contradictions": intelligence.contradictions,
        }


identity_workflow_matrix = IdentityWorkflowMatrixCoordinator()


def build_identity_graph(*args: Any, **kwargs: Any) -> IdentityGraphV1:
    """Lazy compatibility wrapper for the canonical graph builder.

    Keeping the import lazy avoids a module cycle with the replay engine while
    making the Phase 2 identity boundary discoverable to callers.
    """
    from core.authorization_engine import build_identity_graph as _build
    return _build(*args, **kwargs)


def plan_identity_coverage(*args: Any, **kwargs: Any) -> Any:
    """Lazy compatibility wrapper for the canonical coverage planner."""
    from core.authorization_engine import plan_identity_coverage as _plan
    return _plan(*args, **kwargs)


__all__ = [
    "PROOF_ROLES",
    "IdentityWorkflowMatrixCoordinator",
    "identity_workflow_matrix",
    "build_identity_graph",
    "plan_identity_coverage",
]
