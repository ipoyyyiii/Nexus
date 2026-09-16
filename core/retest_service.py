"""Bounded retest execution against a fresh, proof-backed baseline."""

from typing import Any, Dict

from core.evidence_service import EvidenceService
from core.session_store import SessionStore
from core.workflow_models import RecordStatus
from core.proof_pipeline import proof_pipeline
from core.structured_contract import ToolResultV1


class RetestService:
    def __init__(self, sessions: SessionStore, evidence: EvidenceService):
        self.sessions = sessions
        self.evidence = evidence

    def prepare(self, session_id: str, finding_id: str) -> Dict[str, Any]:
        state = self.sessions.load_state(session_id)
        finding = next((item for item in state.workflow.findings if item.finding_id == finding_id), None)
        if not finding:
            raise ValueError("Finding not found.")
        if finding.status not in {RecordStatus.VALIDATED.value, RecordStatus.REOPENED.value, RecordStatus.SUSPECTED.value}:
            raise ValueError(f"Finding status '{finding.status}' is not retestable.")
        original = [item.__dict__ for item in state.workflow.evidence if item.evidence_id in finding.evidence_ids]
        original_ids = sorted({str(item.get("evidence_id", "")) for item in original if item.get("evidence_id")})
        return {
            "finding": finding.__dict__,
            "original_evidence": original,
            "fingerprint": getattr(finding, "fingerprint", ""),
            "required_evidence_roles": ["baseline", "negative_control", "test", "reproduction"],
            "original_evidence_ids": original_ids,
            "procedure": "Repeat the original bounded validation using a fresh baseline and the same authorized scope.",
            "fresh_observations_required": True,
            "same_fingerprint_required": True,
            "reuse_original_observations": False,
            "proof_contract": "retest.v2",
            "requires_approval": True,
        }

    def record(self, session_id: str, finding_id: str, status: str, comparison: str, evidence: Dict[str, Any]) -> Dict[str, Any]:
        allowed = {"fixed", "still_vulnerable", "inconclusive", "reopened"}
        if status not in allowed:
            raise ValueError(f"Retest status must be one of: {', '.join(sorted(allowed))}")
        state = self.sessions.load_state(session_id)
        finding = next((item for item in state.workflow.findings if item.finding_id == finding_id), None)
        if not finding:
            raise ValueError("Finding not found")
        stored = self.evidence.add(
            session_id=session_id,
            source="retest",
            summary=comparison,
            target_url=evidence.get("target_url", ""),
            method=evidence.get("method", "GET"),
            request=evidence.get("request", ""),
            response=evidence.get("response", ""),
            confidence=evidence.get("confidence", "medium"),
            tool_run_id=evidence.get("tool_run_id", ""),
        )
        finding.status = {
            "fixed": RecordStatus.FIXED.value,
            "still_vulnerable": RecordStatus.VALIDATED.value,
            "reopened": RecordStatus.REOPENED.value,
            "inconclusive": RecordStatus.INCONCLUSIVE.value,
        }[status]
        for retest in state.workflow.retests:
            if retest.finding_id == finding_id and retest.status == RecordStatus.PENDING.value:
                retest.status = status
                retest.comparison = comparison[:4000]
                retest.retest_evidence_ids = [stored.evidence_id]
        state.workflow.record_event(
            "retest_result",
            finding_id=finding_id,
            status=status,
            evidence_id=stored.evidence_id,
            proof_backed=bool(evidence.get("proof_backed", False)),
        )
        self.sessions.save_state(session_id, state)
        return {"finding": finding.__dict__, "evidence": stored.__dict__, "status": status}

    def compare_structured_results(
        self,
        session_id: str,
        original_result: Dict[str, Any],
        retest_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Compare a fresh structured retest without trusting caller status."""
        self.sessions.require(session_id)
        comparison = proof_pipeline.compare_retest(
            ToolResultV1(**original_result),
            ToolResultV1(**retest_result),
        )
        return comparison.model_dump(mode="json")

    def record_structured(
        self,
        session_id: str,
        finding_id: str,
        original_result: Dict[str, Any],
        retest_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Record only the status derived by the deterministic proof pipeline.

        The caller cannot choose ``fixed`` or ``still_vulnerable`` here.  The
        structured results must share one fingerprint, use disjoint fresh
        observations, and satisfy the same validator gates as the original
        proof.
        """
        comparison = proof_pipeline.compare_retest(
            ToolResultV1(**original_result),
            ToolResultV1(**retest_result),
        )
        if comparison.status == "inconclusive":
            return {
                "status": "inconclusive",
                "comparison": comparison.model_dump(mode="json"),
                "recorded": False,
            }
        target = str(retest_result.get("target") or "")
        evidence_ids = list(comparison.retest_evidence_ids)
        result = self.record(
            session_id,
            finding_id,
            comparison.status,
            "Deterministic retest proof: " + comparison.status,
            {
                "target_url": target,
                "method": "GET",
                "confidence": "high",
                "tool_run_id": str(retest_result.get("tool_run_id") or ""),
                "proof_backed": True,
                "request": "",
                "response": "",
            },
        )
        result["comparison"] = comparison.model_dump(mode="json")
        result["proof_evidence_ids"] = evidence_ids
        result["recorded"] = True
        return result

    # Explicit alias used by callers that treat retest as a proof operation.
    record_proof = record_structured
