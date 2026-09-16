"""Deterministic business-invariant compiler and evaluator."""

from __future__ import annotations

import re
import hashlib
import json
from typing import Any, Dict, Iterable, List, Optional, Tuple

from core.browser_workflow_contract import (
    BusinessInvariantV1,
    InvariantCheckV1,
    InvariantEvaluationV1,
)
from core.structured_contract import CandidateFindingV1
from core.redact import redact


RULE_REGISTRY = {
    "ownership",
    "tenant_isolation",
    "server_authoritative",
    "numeric_consistency",
    "single_use",
    "idempotency",
    "allowed_transition",
    "sequence",
    "separation_of_duties",
    "cross_session_consistency",
}

EFFECT_CONTRACT_ROLES = (
    "baseline",
    "negative_control",
    "test",
    "reproduction",
    "cleanup",
)


def _effect_count(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def _has_measured_effect(row: Dict[str, Any]) -> bool:
    return bool(
        _effect_count(row.get("effect_count")) > 0
        or row.get("state_changed")
        or row.get("impact_marker")
        or row.get("effect_id")
        or row.get("effect_digest")
        or row.get("server_effect_digest")
    )


def _safe_effect_row(row: Any) -> Dict[str, Any]:
    """Keep effect evidence typed and redactable at the producer boundary."""
    source = dict(row or {}) if isinstance(row, dict) else {}
    safe: Dict[str, Any] = {
        "state_digest": str(source.get("state_digest") or source.get("server_state_digest") or ""),
        "effect_digest": str(source.get("effect_digest") or source.get("server_effect_digest") or ""),
        "effect_id": str(source.get("effect_id") or ""),
        "effect_count": _effect_count(source.get("effect_count")),
        "state_changed": bool(source.get("state_changed")),
        "impact_marker": redact(str(source.get("impact_marker") or ""))[:200] if source.get("impact_marker") else "",
        "clean_context": bool(source.get("clean_context")),
        "verified": bool(source.get("verified") or source.get("cleanup_verified")),
        "cleanup_verified": bool(source.get("cleanup_verified") or source.get("verified")),
        "evidence_ids": sorted({str(item) for item in source.get("evidence_ids", []) if item}),
        "identity_id": redact(str(source.get("identity_id") or ""))[:200],
        "auth_context_id": redact(str(source.get("auth_context_id") or ""))[:200],
        "entity_fingerprint": str(source.get("entity_fingerprint") or ""),
        "transition_ids": sorted({str(item) for item in source.get("transition_ids", []) if item}),
    }
    return safe


def _effect_contract_digest(bundle: Dict[str, Dict[str, Any]]) -> str:
    payload = json.dumps(bundle, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:40]


def _field(state: Dict[str, Any], path: str) -> Any:
    value: Any = state
    for part in (path or "").split("."):
        if not part:
            continue
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


class BusinessInvariantCompiler:
    REQUIRED_FIELDS = {
        "ownership": ("owner_identity_id",),
        "tenant_isolation": ("owner_identity_id",),
        "server_authoritative": ("client_field", "server_field", "expected_field"),
        "numeric_consistency": ("left", "right"),
        "single_use": (),
        "idempotency": (),
        "allowed_transition": ("field", "allowed"),
        "sequence": ("required_sequence",),
        "separation_of_duties": ("actor_identity_id", "approver_identity_id"),
        "cross_session_consistency": ("field",),
    }

    def compile(self, draft: str, session_id: str, source: str = "llm_draft") -> BusinessInvariantV1:
        text = str(draft or "").strip()
        lowered = text.lower()
        mapping = (
            (("tenant", "cross-tenant", "other tenant"), "tenant_isolation"),
            (("owner", "ownership", "object owner"), "ownership"),
            (("server authoritative", "server-authoritative", "authoritative"), "server_authoritative"),
            (("role", "authorization boundary", "privilege boundary"), "ownership"),
            (("coupon", "single use", "once", "duplicate"), "single_use"),
            (("idempot", "repeat", "duplicate submission"), "idempotency"),
            (("status", "state transition", "pending", "complete"), "allowed_transition"),
            (("approve", "approval", "separation", "self-approval"), "separation_of_duties"),
            (("sequence", "before", "prerequisite", "order"), "sequence"),
            (("cross-session", "cross session", "session consistency", "state consistency"), "cross_session_consistency"),
            (("price", "total", "balance", "quantity", "amount"), "numeric_consistency"),
            (("server", "client"), "server_authoritative"),
        )
        rule_type = next((rule for terms, rule in mapping if any(term in lowered for term in terms)), "")
        if rule_type not in RULE_REGISTRY:
            raise ValueError("Invariant draft cannot be compiled to a supported deterministic rule.")
        return BusinessInvariantV1(
            session_id=session_id,
            name=text[:1000],
            rule_type=rule_type,
            source=source,
            status="draft",
            rule={"draft": text},
        )

    def compile_typed(
        self,
        draft: str,
        session_id: str,
        rule: Dict[str, Any],
        source: str = "operator",
    ) -> BusinessInvariantV1:
        """Compile a reviewed draft only when its typed rule is complete.

        The LLM may suggest ``draft`` text, but it cannot fill missing target
        fields.  Operators or observed state must supply those fields.
        """
        invariant = self.compile(draft, session_id, source)
        typed = dict(rule or {})
        if "draft" in typed:
            typed.pop("draft", None)
        missing = [name for name in self.REQUIRED_FIELDS.get(invariant.rule_type, ()) if not typed.get(name)]
        if missing:
            raise ValueError(
                f"Typed invariant {invariant.rule_type} is missing required fields: {', '.join(missing)}"
            )
        invariant.rule = typed
        invariant.compiled = True
        invariant.status = "draft"
        return invariant

    def validate_typed(self, invariant: BusinessInvariantV1) -> List[str]:
        if invariant.rule_type not in RULE_REGISTRY:
            return ["unsupported_rule_type"]
        rule = dict(invariant.rule or {})
        return [
            name for name in self.REQUIRED_FIELDS.get(invariant.rule_type, ())
            if not rule.get(name)
        ]


class BusinessInvariantEngine:
    def __init__(self, mode: str = "autonomous"):
        self.mode = "autonomous"

    def evaluate(
        self,
        invariant: BusinessInvariantV1,
        transitions: Optional[Iterable[Dict[str, Any]]] = None,
        runs: Optional[Iterable[Dict[str, Any]]] = None,
        observations: Optional[Iterable[Dict[str, Any]]] = None,
        effect_bundle: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Tuple[InvariantEvaluationV1, Optional[CandidateFindingV1]]:
        transitions = list(transitions or [])
        runs = list(runs or [])
        observations = list(observations or [])
        checks: List[InvariantCheckV1] = []
        rule = dict(invariant.rule or {})
        if "draft" in rule and len(rule) == 1:
            return self._inconclusive(invariant, "Invariant must be reviewed and compiled into typed rule fields.")
        missing_typed = business_invariant_compiler.validate_typed(invariant)
        if missing_typed:
            return self._inconclusive(
                invariant,
                "Typed invariant is incomplete: " + ", ".join(missing_typed),
            )

        dispatch = {
            "ownership": self._ownership,
            "tenant_isolation": self._ownership,
            "server_authoritative": self._server_authoritative,
            "numeric_consistency": self._numeric_consistency,
            "single_use": self._single_use,
            "idempotency": self._idempotency,
            "allowed_transition": self._allowed_transition,
            "sequence": self._sequence,
            "separation_of_duties": self._separation_of_duties,
            "cross_session_consistency": self._cross_session_consistency,
        }
        evaluator = dispatch.get(invariant.rule_type)
        if not evaluator:
            return self._inconclusive(invariant, f"Unsupported deterministic rule: {invariant.rule_type}.")
        decision, checks, reason, evidence_ids = evaluator(rule, transitions, runs, observations)
        effect_evaluation: Optional[Dict[str, Any]] = None
        if effect_bundle is not None:
            bundle = {
                role: dict(effect_bundle.get(role) or {})
                for role in EFFECT_CONTRACT_ROLES
            }
            effect_evaluation = self.evaluate_effect_contract(**{
                "baseline": bundle["baseline"],
                "control": bundle["negative_control"],
                "test": bundle["test"],
                "reproduction": bundle["reproduction"],
                "cleanup": bundle["cleanup"],
            })
            if decision == "violated" and effect_evaluation["decision"] != "validated":
                decision = "inconclusive"
                reason = "Business invariant violation lacks a complete typed effect contract."
                evidence_ids = sorted(set(evidence_ids + effect_evaluation["evidence_ids"]))
        score = 1.0 if decision == "violated" else (0.9 if decision == "satisfied" else 0.0)
        evaluation = InvariantEvaluationV1(
            invariant_id=invariant.invariant_id,
            invariant_version=invariant.rule_version,
            decision=decision,
            score=score,
            reason=reason,
            checks=checks,
            evidence_ids=sorted(set(evidence_ids)),
            run_ids=sorted({str(run.get("run_id", "")) for run in runs if run.get("run_id")}),
            graph_id=getattr(invariant, "graph_id", ""),
            workflow_matrix_id=getattr(invariant, "workflow_matrix_id", ""),
            compiler_version=getattr(invariant, "compiler_version", "1.1"),
            input_digest=hashlib.sha256(json.dumps({
                "invariant": invariant.model_dump(mode="json"),
                "transitions": transitions,
                "runs": runs,
                "observations": observations,
            }, sort_keys=True, default=str).encode("utf-8")).hexdigest(),
            cleanup_status=(
                "verified" if effect_evaluation and effect_evaluation["effect_bundle"]["cleanup"].get("verified")
                else "unknown"
            ),
        )
        candidate = None
        if decision == "violated":
            candidate = CandidateFindingV1(
                title=invariant.name,
                vuln_type="business_logic",
                severity=str(rule.get("severity", "MEDIUM")).upper(),
                target_url=str(rule.get("target_url", "")),
                status="suspected",
                confidence_score=0.7,
                confidence_reasons=[reason, "deterministic invariant evaluation"],
                observation_ids=sorted(set(evidence_ids)),
                metadata={
                    "invariant_id": invariant.invariant_id,
                    "rule_type": invariant.rule_type,
                    "evaluation_id": evaluation.evaluation_id,
                    "assessment_mode": self.mode,
                    "typed_rule": True,
                    "graph_id": getattr(invariant, "graph_id", ""),
                    "workflow_matrix_id": getattr(invariant, "workflow_matrix_id", ""),
                    "entity_fingerprint": (invariant.required_entity_fingerprints or [rule.get("entity_fingerprint", "")])[0],
                    "identity_ids": list(invariant.required_identity_ids),
                    "reproduced": bool(rule.get("reproduced", False)),
                    "cleanup_verified": bool(rule.get("cleanup_verified", False)),
                    "evidence_roles": sorted({
                        str(item.get("role", ""))
                        for item in observations
                        if item.get("role")
                    }),
                    "typed_effects": bool(effect_bundle),
                    "effect_contract_digest": _effect_contract_digest({
                        key: _safe_effect_row(value)
                        for key, value in (effect_bundle or {}).items()
                    }) if effect_bundle else "",
                    "effect_contract": effect_evaluation["effect_bundle"] if effect_evaluation else {},
                },
            ).ensure_fingerprint()
            evaluation.candidate_id = candidate.candidate_id
        return evaluation, candidate

    def _inconclusive(self, invariant: BusinessInvariantV1, reason: str):
        return (
            InvariantEvaluationV1(invariant_id=invariant.invariant_id, reason=reason),
            None,
        )

    @staticmethod
    def _check(name: str, passed: bool, details: Dict[str, Any], evidence: List[str]) -> InvariantCheckV1:
        return InvariantCheckV1(name=name, passed=passed, details=details, evidence_ids=evidence)

    def _ownership(self, rule, transitions, runs, observations):
        if not runs:
            return "inconclusive", [], "Identity comparison is missing.", []
        expected = rule.get("owner_identity_id") or rule.get("expected_identity_id")
        unauthorized = [run for run in runs if run.get("identity_id") and expected and run.get("identity_id") != expected]
        if not expected or not unauthorized:
            return "inconclusive", [self._check("identity_contexts", False, {"required": 2}, [])], "Owner and non-owner contexts are required.", []
        evidence = [eid for run in unauthorized for eid in run.get("evidence_ids", [])]
        allowed = any(str(run.get("semantic_result", "")).lower() in {"allow", "unexpected_allow"} for run in unauthorized)
        check = self._check("non_owner_denied", not allowed, {"unexpected_allow": allowed}, evidence)
        return ("violated" if allowed else "satisfied"), [check], ("Non-owner context was allowed." if allowed else "Non-owner context was denied."), evidence

    def _server_authoritative(self, rule, transitions, runs, observations):
        if not transitions:
            return "inconclusive", [], "A before/after transition is required.", []
        client_field = str(rule.get("client_field", "client_value"))
        server_field = str(rule.get("server_field", "server_value"))
        expected_field = str(rule.get("expected_field", "expected_value"))
        checks, evidence = [], []
        violated = False
        for item in transitions:
            before = item.get("before_state", {})
            after = item.get("after_state", {})
            client = _field(before, client_field)
            server = _field(after, server_field)
            expected = _field(after, expected_field)
            if client is None or server is None:
                continue
            mismatch = expected is not None and client != expected
            if mismatch and server == client:
                violated = True
            evidence.extend(item.get("observation_ids", []))
        if not evidence:
            return "inconclusive", [], "Required client/server fields are missing.", []
        checks.append(self._check("server_recomputes_value", not violated, {"violated": violated}, evidence))
        return ("violated" if violated else "satisfied"), checks, ("Server accepted client-controlled authoritative value." if violated else "Server-authoritative value held."), evidence

    def _numeric_consistency(self, rule, transitions, runs, observations):
        if not transitions:
            return "inconclusive", [], "A transition with numeric fields is required.", []
        left = str(rule.get("left", "total"))
        right = str(rule.get("right", "expected_total"))
        tolerance = float(rule.get("tolerance", 0))
        evidence = []
        mismatches = 0
        compared = 0
        for item in transitions:
            state = item.get("after_state", {})
            a, b = _field(state, left), _field(state, right)
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                compared += 1
                mismatches += abs(float(a) - float(b)) > tolerance
                evidence.extend(item.get("observation_ids", []))
        if not compared:
            return "inconclusive", [], "No comparable numeric fields were captured.", evidence
        violated = mismatches > 0
        return (
            "violated" if violated else "satisfied",
            [self._check("numeric_relation", not violated, {"compared": compared, "mismatches": mismatches}, evidence)],
            "Numeric aggregate is inconsistent." if violated else "Numeric aggregate is consistent.",
            evidence,
        )

    def _single_use(self, rule, transitions, runs, observations):
        results = [str(item.get("result") or item.get("semantic_result") or "") for item in runs]
        results = [item for item in results if item]
        if len(results) < 2:
            return "inconclusive", [], "At least two repeated attempts are required.", []
        successes = sum(item.lower() in {"success", "allow", "accepted", "created"} for item in results)
        violated = successes > 1
        evidence = [eid for run in runs for eid in run.get("evidence_ids", [])]
        return ("violated" if violated else "satisfied"), [self._check("single_success", not violated, {"successes": successes}, evidence)], ("Single-use action succeeded more than once." if violated else "Single-use action was enforced."), evidence

    def _idempotency(self, rule, transitions, runs, observations):
        """Evaluate idempotency from server-side effects, never response text.

        Response fingerprints remain useful telemetry, but they are not proof:
        an application can return two different responses for one effect or the
        same response for two duplicated effects.  Stage 18 therefore requires
        an effect marker/count or an entity version/state transition.
        """
        if len(runs) < 2:
            return "inconclusive", [], "At least two repeated attempts are required.", []
        evidence = [eid for run in runs for eid in run.get("evidence_ids", [])]
        effect_counts = [run.get("server_effect_count") for run in runs]
        effect_counts = [int(value) for value in effect_counts if isinstance(value, (int, float))]
        effect_ids = [str(run.get("effect_id", "")) for run in runs if run.get("effect_id")]
        versions = [run.get("entity_version") for run in runs]
        versions = [str(value) for value in versions if value is not None and str(value)]
        duplicate_flags = [bool(run.get("duplicate_effect")) for run in runs]
        if not effect_counts and not effect_ids and not versions and not any(duplicate_flags):
            return "inconclusive", [self._check("server_side_effect_evidence", False, {"required": True}, evidence)], "Server-side effect evidence is required; response fingerprints are insufficient.", evidence
        violated = any(count > 1 for count in effect_counts) or any(duplicate_flags)
        if len(versions) >= 2 and len(set(versions)) > 1 and not rule.get("allow_version_change", False):
            violated = True
        effect_detail = {
            "effect_counts": effect_counts,
            "unique_effect_ids": len(set(effect_ids)),
            "entity_versions": versions,
            "duplicate_effect": any(duplicate_flags),
        }
        evidence = [eid for run in runs for eid in run.get("evidence_ids", [])]
        return ("violated" if violated else "satisfied"), [self._check("server_side_idempotency", not violated, effect_detail, evidence)], ("Repeated submission produced duplicate server-side effects." if violated else "Repeated submission was idempotent."), evidence

    @staticmethod
    def evaluate_effect_contract(
        *,
        baseline: Dict[str, Any],
        control: Dict[str, Any],
        test: Dict[str, Any],
        reproduction: Dict[str, Any],
        cleanup: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Evaluate a chain/business effect bundle using measured state.

        This helper is intentionally pure and redaction-free at the boundary:
        callers pass already-redacted state snapshots.  It is shared by local
        fixtures and runtime adapters so benchmark behavior cannot diverge from
        production validation semantics.
        """
        rows = {
            "baseline": _safe_effect_row(baseline),
            "negative_control": _safe_effect_row(control),
            "test": _safe_effect_row(test),
            "reproduction": _safe_effect_row(reproduction),
            "cleanup": _safe_effect_row(cleanup),
        }
        checks: List[Dict[str, Any]] = []
        evidence: List[str] = []

        def add(name: str, passed: bool, reason: str, *items: Dict[str, Any]) -> None:
            ids: List[str] = []
            for item in items:
                ids.extend(str(value) for value in item.get("evidence_ids", []) if value)
            evidence.extend(ids)
            checks.append({"check_id": name, "passed": bool(passed), "reason": reason, "evidence_ids": sorted(set(ids))})

        add("baseline_present", bool(rows["baseline"].get("state_digest")), "Baseline state digest is required.", rows["baseline"])
        add("control_present", bool(rows["negative_control"].get("state_digest")), "Negative control state digest is required.", rows["negative_control"])
        add("test_effect_measured", _has_measured_effect(rows["test"]), "Test must contain a server-side effect or measurable state change.", rows["test"])
        add(
            "clean_reproduction",
            bool(
                rows["reproduction"].get("clean_context")
                and _has_measured_effect(rows["reproduction"])
            ),
            "Impact must reproduce from a clean context.",
            rows["reproduction"],
        )
        add("cleanup_verified", bool(rows["cleanup"].get("verified")), "Cleanup verification is mandatory.", rows["cleanup"])
        control_safe = not _has_measured_effect(rows["negative_control"])
        add("negative_control_safe", control_safe, "Control must not create the measured effect.", rows["negative_control"])

        for role in EFFECT_CONTRACT_ROLES:
            add(
                f"{role}_evidence_linked",
                bool(rows[role].get("evidence_ids")),
                f"Typed effect role '{role}' must link to evidence.",
                rows[role],
            )

        entity_fingerprints = {
            str(row.get("entity_fingerprint"))
            for row in rows.values()
            if row.get("entity_fingerprint")
        }
        if entity_fingerprints:
            add(
                "same_entity",
                len(entity_fingerprints) == 1,
                "All typed effect rows must describe the same entity fingerprint.",
                *rows.values(),
            )
        passed = all(item["passed"] for item in checks)
        return {
            "decision": "validated" if passed else "inconclusive",
            "checks": checks,
            "evidence_ids": sorted(set(evidence)),
            "evidence_complete": bool(checks) and all(bool(item["evidence_ids"]) for item in checks),
            "typed": True,
            "required_roles": list(EFFECT_CONTRACT_ROLES),
            "effect_bundle": rows,
            "contract_digest": _effect_contract_digest(rows),
            "missing_roles": [
                role for role in EFFECT_CONTRACT_ROLES
                if not rows[role].get("evidence_ids")
            ],
        }

    def _allowed_transition(self, rule, transitions, runs, observations):
        allowed = {tuple(item) for item in rule.get("allowed", []) if isinstance(item, list) and len(item) == 2}
        if not transitions or not allowed:
            return "inconclusive", [], "Allowed transition graph or transition evidence is missing.", []
        violations, evidence = [], []
        for item in transitions:
            before, after = item.get("before_state", {}), item.get("after_state", {})
            from_value = _field(before, str(rule.get("field", "status")))
            to_value = _field(after, str(rule.get("field", "status")))
            if from_value is None or to_value is None:
                continue
            evidence.extend(item.get("observation_ids", []))
            if (from_value, to_value) not in allowed:
                violations.append([from_value, to_value])
        if not evidence:
            return "inconclusive", [], "Status fields are missing from transitions.", []
        violated = bool(violations)
        return ("violated" if violated else "satisfied"), [self._check("allowed_transition", not violated, {"violations": violations}, evidence)], ("Illegal state transition observed." if violated else "State transitions matched policy."), evidence

    def _sequence(self, rule, transitions, runs, observations):
        sequence = list(rule.get("observed_sequence") or [])
        required = list(rule.get("required_sequence") or [])
        if not sequence or not required:
            return "inconclusive", [], "Required and observed sequences are missing.", []
        positions = [sequence.index(item) if item in sequence else -1 for item in required]
        violated = -1 in positions or positions != sorted(positions)
        evidence = [eid for item in transitions for eid in item.get("observation_ids", [])]
        return ("violated" if violated else "satisfied"), [self._check("required_sequence", not violated, {"positions": positions}, evidence)], ("Required sequence was bypassed." if violated else "Required sequence held."), evidence

    def _separation_of_duties(self, rule, transitions, runs, observations):
        actor, approver = rule.get("actor_identity_id"), rule.get("approver_identity_id")
        if not actor or not approver:
            return "inconclusive", [], "Actor and approver identities are required.", []
        violated = actor == approver
        evidence = [eid for run in runs for eid in run.get("evidence_ids", [])]
        return ("violated" if violated else "satisfied"), [self._check("distinct_identities", not violated, {"actor": actor, "approver": approver}, evidence)], ("Actor approved its own action." if violated else "Separation of duties held."), evidence

    def _cross_session_consistency(self, rule, transitions, runs, observations):
        field = str(rule.get("field", "status"))
        values = [_field(item.get("after_state", {}), field) for item in transitions]
        values = [value for value in values if value is not None]
        if len(values) < 2:
            return "inconclusive", [], "At least two clean-session states are required.", []
        violated = len({str(value) for value in values}) > 1
        evidence = [eid for item in transitions for eid in item.get("observation_ids", [])]
        return ("violated" if violated else "satisfied"), [self._check("cross_session_value", not violated, {"values": values}, evidence)], ("Cross-session state diverged unexpectedly." if violated else "Cross-session state was consistent."), evidence


business_invariant_compiler = BusinessInvariantCompiler()
business_invariant_engine = BusinessInvariantEngine()
