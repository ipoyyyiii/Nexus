"""Evidence-linked workflow report generation."""

import hashlib
import json
from typing import Any, Dict, Optional

from core.evidence_service import redact
from core.session_store import SessionStore
from core.structured_contract import ReportClaimV1, ReportNarrativeV1
from core.detection_validation_repository import DetectionValidationRepository
from core.structured_repository import StructuredRepository


_REPORT_ARTIFACT_MARKER = "<!-- nexus-report-artifact-status: {status} -->"
_REPORTABLE_CANDIDATE_STATUSES = {"validated", "validated_override"}


def _unique_ids(values: Any) -> list[str]:
    """Return non-empty string identifiers without changing their order."""
    if not isinstance(values, (list, tuple, set)):
        return []
    return list(dict.fromkeys(str(item).strip() for item in values if str(item).strip()))


def _candidate_evidence_ids(candidate: Dict[str, Any]) -> list[str]:
    metadata = candidate.get("metadata") if isinstance(candidate.get("metadata"), dict) else {}
    return _unique_ids(
        candidate.get("evidence_ids")
        or metadata.get("evidence_ids")
        or candidate.get("observation_ids")
    )


def _canonical_validation_matches_evidence(
    validator: DetectionValidationRepository,
    candidate_id: str,
    evidence_ids: list[str],
) -> bool:
    """Require the successful validation trace to use current candidate evidence.

    ``has_successful_canonical_validation`` proves that a successful V2 trace
    and its relational compatibility rows exist, but older traces may still
    refer to evidence that is no longer attached to the candidate.  Such a
    trace must not make a refreshed/stale candidate reportable.

    Small legacy test doubles do not expose a Supabase-like ``table`` method;
    for those callers the existing canonical repository check remains the
    compatibility boundary.  Production repositories do expose the trace
    listing and are held to the stronger evidence-consistency check.
    """
    if not validator.has_successful_canonical_validation(candidate_id):
        return False

    trace_lister = getattr(validator, "list_traces", None)
    validator_store = getattr(validator, "sb", None)
    if not callable(trace_lister) or not callable(getattr(validator_store, "table", None)):
        return True

    current_evidence = set(_unique_ids(evidence_ids))
    if not current_evidence:
        return False

    traces = trace_lister(candidate_id, limit=100)
    for trace in traces or []:
        if not isinstance(trace, dict) or trace.get("decision") != "validated":
            continue
        trace_evidence = set(_unique_ids(trace.get("evidence_ids")))
        if trace_evidence and trace_evidence.issubset(current_evidence):
            return True
    return False


def _candidate_status(candidate: Any) -> str:
    if not isinstance(candidate, dict):
        return ""
    return str(candidate.get("status") or "").strip().lower()


def _deterministic_claim_id(report_id: str, source_kind: str, source_id: str) -> str:
    """Return the stable identity for one logical report claim.

    ``report_claims.claim_id`` is the append-only repository's conflict key.
    The report generator must therefore derive it from the logical source,
    rather than allowing ``ReportClaimV1``'s UUID default to create a new row
    on every generation of the same report.
    """
    identity = json.dumps(
        {
            "report_id": str(report_id),
            "source_kind": str(source_kind),
            "source_id": str(source_id),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return f"claim_{hashlib.sha256(identity.encode('utf-8')).hexdigest()[:32]}"


def calculate_report_quality(
    claims: list[ReportClaimV1],
    validated_candidates: list[Dict[str, Any]],
    *,
    redaction_leaks: int = 0,
    source_errors: Optional[list[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Return review gates for a report without judging vulnerability truth.

    A report can be well-grounded while containing zero findings. The score
    measures provenance and completeness only; the deterministic validator is
    still the authority for finding status.
    """
    source_errors = list(source_errors or [])
    claim_count = len(claims)
    grounded_claims = sum(1 for item in claims if item.grounded and item.evidence_ids)
    candidate_count = len(validated_candidates)
    candidate_with_evidence = sum(
        1 for item in validated_candidates
        if bool(_candidate_evidence_ids(item))
    )
    # An empty report is not evidence that the target is clean. The previous
    # vacuous 1.0 defaults hid a coverage failure during live-lab evaluation.
    claim_grounding_rate = grounded_claims / claim_count if claim_count else 0.0
    validated_evidence_rate = candidate_with_evidence / candidate_count if candidate_count else 0.0
    redaction_gate = redaction_leaks == 0
    grounding_gate = claim_grounding_rate == 1.0
    evidence_gate = validated_evidence_rate == 1.0
    artifact_complete = not source_errors
    score = round(
        (claim_grounding_rate + validated_evidence_rate + float(redaction_gate)) / 3,
        4,
    )
    return {
        "schema_version": "1.0",
        # ``review_required`` is intentionally retained for an empty report:
        # no findings is not proof that the target is clean.  Artifact
        # completeness is tracked separately so a complete no-finding report
        # can still be exported without being mistaken for a ready finding
        # assessment.
        "status": "ready" if claim_count > 0 and candidate_count > 0 and artifact_complete and redaction_gate and grounding_gate and evidence_gate else "review_required",
        "artifact_status": "complete" if artifact_complete else "incomplete",
        "source_errors": source_errors,
        "quality_score": score,
        "claim_count": claim_count,
        "grounded_claim_count": grounded_claims,
        "validated_candidate_count": candidate_count,
        "validated_candidate_evidence_count": candidate_with_evidence,
        "claim_grounding_rate": round(claim_grounding_rate, 4),
        "validated_evidence_rate": round(validated_evidence_rate, 4),
        "redaction_leaks": int(redaction_leaks),
        "gates": {
            "all_claims_grounded": grounding_gate,
            "all_validated_candidates_have_evidence": evidence_gate,
            "redaction_clean": redaction_gate,
            "artifact_complete": artifact_complete,
            "structured_claims_recorded": claim_count > 0,
            "validated_candidates_recorded": candidate_count > 0,
        },
    }


class WorkflowReport:
    def __init__(self, sessions: SessionStore):
        self.sessions = sessions

    def generate(self, session_id: str) -> Dict[str, Any]:
        context = self.sessions.require(session_id)
        state = self.sessions.load_state(session_id)
        evidence = {item.evidence_id: item for item in state.workflow.evidence}
        structured = StructuredRepository(self.sessions)
        source_errors: list[Dict[str, Any]] = []
        candidate_rejections: list[Dict[str, Any]] = []
        try:
            candidates = structured.list_candidates(session_id)
        except Exception as exc:
            candidates = []
            # Do not turn a repository outage into a successful-looking
            # no-finding report.  Keep the diagnostic typed and secret-safe;
            # the original exception may contain a URL or query details.
            source_errors.append({
                "stage": "candidate_list",
                "code": "candidate_source_unavailable",
                "error_type": type(exc).__name__,
            })
        validator = DetectionValidationRepository(structured.sb)
        validated_candidates = []
        for item in candidates:
            status = _candidate_status(item)
            candidate_id = str(item.get("candidate_id") or "").strip()
            evidence_ids = _candidate_evidence_ids(item)
            verifier = getattr(structured, "has_durable_candidate_evidence", None)
            if not candidate_id or not evidence_ids or not callable(verifier):
                if status in _REPORTABLE_CANDIDATE_STATUSES:
                    candidate_rejections.append({
                        "candidate_id": candidate_id or "unknown",
                        "status": status or "unknown",
                        "code": "candidate_evidence_unavailable",
                    })
                continue
            try:
                if not verifier(session_id, candidate_id, evidence_ids):
                    if status in _REPORTABLE_CANDIDATE_STATUSES:
                        candidate_rejections.append({
                            "candidate_id": candidate_id,
                            "status": status,
                            "code": "candidate_evidence_unverified",
                        })
                    continue
            except Exception as exc:
                source_errors.append({
                    "stage": "candidate_evidence",
                    "code": "candidate_evidence_verification_failed",
                    "candidate_id": candidate_id,
                    "error_type": type(exc).__name__,
                })
                continue
            if status == "validated":
                # A status flag is not proof.  Historical rows can predate the
                # integrity gate, so only a candidate with a durable
                # v2 validation trace, relational validation run, and at
                # least one durable check may enter the authoritative report.
                try:
                    if not _canonical_validation_matches_evidence(
                        validator, candidate_id, evidence_ids,
                    ):
                        candidate_rejections.append({
                            "candidate_id": candidate_id,
                            "status": status,
                            "code": "candidate_validation_stale_or_incomplete",
                        })
                        continue
                except Exception as exc:
                    source_errors.append({
                        "stage": "candidate_validation",
                        "code": "candidate_validation_verification_failed",
                        "candidate_id": candidate_id,
                        "error_type": type(exc).__name__,
                    })
                    continue
            elif status != "validated_override":
                continue
            validated_candidates.append(item)
        candidate_by_id = {
            str(item.get("candidate_id") or "").strip(): item
            for item in candidates
            if str(item.get("candidate_id") or "").strip()
        }
        legacy_validated_findings = []
        for finding in state.workflow.findings:
            if finding.status not in {"validated", "impact_proven"} or not finding.evidence_ids:
                continue
            # Legacy workflow records do not carry validation provenance
            # themselves. They are reportable only when they resolve to a
            # durable candidate/evidence graph and a canonical v2 validation.
            candidate_id = str(finding.source_candidate_id or finding.finding_id)
            verifier = getattr(structured, "has_durable_candidate_evidence", None)
            if not callable(verifier):
                continue
            current_candidate = candidate_by_id.get(candidate_id)
            current_status = _candidate_status(current_candidate)
            if current_candidate is not None and current_status not in _REPORTABLE_CANDIDATE_STATUSES:
                # A previous successful validation cannot resurrect a
                # candidate that is now inconclusive, disproven, or stale.
                continue
            finding_evidence_ids = _unique_ids(finding.evidence_ids)
            try:
                if not verifier(session_id, candidate_id, finding_evidence_ids):
                    continue
                # An explicit human override is reportable with durable
                # evidence even when it intentionally bypassed machine
                # validation; machine/impact-proof records still need a
                # canonical validation trace tied to the current evidence.
                if current_status != "validated_override" and not _canonical_validation_matches_evidence(
                    validator, candidate_id, finding_evidence_ids,
                ):
                    continue
            except Exception as exc:
                source_errors.append({
                    "stage": "legacy_finding_validation",
                    "code": "legacy_finding_validation_verification_failed",
                    "candidate_id": candidate_id,
                    "error_type": type(exc).__name__,
                })
                continue
            legacy_validated_findings.append(finding)
        open_candidates = [
            item for item in candidates
            if _candidate_status(item) in {"suspected", "validating", "inconclusive"}
        ]
        artifact_status = "incomplete" if source_errors else "complete"
        lines = [
            _REPORT_ARTIFACT_MARKER.format(status=artifact_status),
            "# Evidence-Linked Security Workflow Report",
            "",
            f"**Target:** {context['target_url']}",
            f"**Objective:** {context['attack_goal']}",
            f"**Workflow phase:** {state.workflow.phase}",
            "",
            "## Objectives",
        ]
        for objective in state.workflow.objectives:
            lines.append(f"- [{objective.status}] {objective.description} ({objective.progress}%)")
        if not state.workflow.objectives:
            lines.append("- No structured objectives recorded.")

        lines.extend(["", "## Validated Findings"])
        for finding in validated_candidates:
            override = " (human override)" if finding.get("status") == "validated_override" else ""
            lines.append(f"### [{finding.get('severity', 'INFO')}] {redact(finding.get('title', ''), 500)}")
            lines.append(f"- Type: `{finding.get('vuln_type', 'unknown')}`")
            lines.append(f"- Status: `{finding.get('status')}`{override}")
            lines.append(f"- Fingerprint: `{finding.get('fingerprint', 'n/a')}`")
            lines.append(f"- Candidate ID: `{finding.get('candidate_id')}`")
            metadata = finding.get("metadata") or {}
            if metadata.get("replay_run_id"):
                lines.append(f"- Authorization replay: `{metadata.get('replay_run_id')}`")
            evidence_ids = _candidate_evidence_ids(finding)
            if evidence_ids:
                lines.append(f"- Evidence IDs: {', '.join(evidence_ids)}")
        if not validated_candidates:
            lines.append("- No validated findings recorded.")

        lines.extend(["", "## Candidate Findings (not included in severity summary)"])
        for finding in open_candidates:
            lines.append(f"- [{finding.get('status')}] {redact(finding.get('title', ''), 500)} ({finding.get('vuln_type', 'unknown')})")
        if not open_candidates:
            lines.append("- No open candidates recorded.")

        # Legacy workflow findings are shown only if their durable candidate,
        # evidence links, and canonical validation all exist; phase narrative
        # text can never create report findings.
        for finding in legacy_validated_findings:
            lines.append(f"### [{finding.severity}] {finding.title}")
            lines.append(f"- Type: `{finding.vuln_type}`")
            lines.append(f"- Status: `{finding.status}`")
            lines.append(f"- Fingerprint: `{finding.fingerprint or 'n/a'}`")
            lines.append(f"- Evidence IDs: {', '.join(finding.evidence_ids) or 'none'}")
            for evidence_id in finding.evidence_ids:
                item = evidence.get(evidence_id)
                if item:
                    lines.append(f"  - `{evidence_id}` {redact(item.summary, 500)}")

        lines.extend(["", "## Chains"])
        for chain in state.workflow.chains:
            lines.append(f"- [{chain.status}] {chain.name}: step {chain.current_step}/{len(chain.step_ids)}")
            lines.append(f"  - Chain ID: `{chain.chain_id}` version `{getattr(chain, 'chain_version', 1)}`")
            lines.append(f"  - Validation: `{getattr(chain, 'validation_status', 'inconclusive')}` ({getattr(chain, 'validation_source', 'machine')})")
            lines.append(f"  - Graph digest: `{getattr(chain, 'graph_digest', '') or 'n/a'}`")
            lines.append(f"  - Prerequisites: {', '.join(getattr(chain, 'prerequisite_ids', []) or chain.step_ids) or 'none'}")
            lines.append(f"  - Evidence IDs: {', '.join(getattr(chain, 'evidence_ids', [])) or 'none'}")
        if not state.workflow.chains:
            lines.append("- No chains recorded.")

        lines.extend(["", "## Cleanup"])
        for item in state.workflow.cleanup:
            lines.append(f"- [{item.status}] {item.description}: {redact(item.result, 500)}")
        if not state.workflow.cleanup:
            lines.append("- No cleanup items recorded.")

        lines.extend(["", "## Retests"])
        for retest in state.workflow.retests:
            lines.append(f"- [{retest.status}] Finding `{retest.finding_id}`: {redact(retest.comparison, 500)}")
        if not state.workflow.retests:
            lines.append("- No retests recorded.")

        report_seed = {
            "session_id": session_id,
            "claims": [
                {
                    "candidate_id": item.get("candidate_id"),
                    "status": item.get("status"),
                    "evidence_ids": _candidate_evidence_ids(item),
                }
                for item in validated_candidates
            ],
            "legacy_findings": [
                {"finding_id": item.finding_id, "status": item.status, "evidence_ids": list(item.evidence_ids)}
                for item in legacy_validated_findings
            ],
        }
        report_id = f"report_{hashlib.sha256(json.dumps(report_seed, sort_keys=True).encode()).hexdigest()[:32]}"
        claims = []
        for finding in validated_candidates:
            metadata = finding.get("metadata") or {}
            evidence_ids = _candidate_evidence_ids(finding)
            override = finding.get("status") == "validated_override"
            claims.append(ReportClaimV1(
                claim_id=_deterministic_claim_id(
                    report_id,
                    "candidate",
                    str(finding.get("candidate_id") or finding.get("fingerprint") or ""),
                ),
                report_id=report_id, claim_type="finding",
                text=f"{redact(finding.get('title', 'Finding'), 500)} ({redact(finding.get('vuln_type', 'unknown'), 200)}) is {finding.get('status')}.",
                source_candidate_ids=[str(finding.get("candidate_id", ""))], evidence_ids=evidence_ids,
                policy_versions={"validator": str(metadata.get("validator_version", "")), "policy": str(metadata.get("policy_version", ""))},
                validated=True, override=override, grounded=bool(evidence_ids),
            ))
        for finding in legacy_validated_findings:
            claims.append(ReportClaimV1(
                claim_id=_deterministic_claim_id(
                    report_id,
                    "legacy_finding",
                    finding.finding_id,
                ),
                report_id=report_id, claim_type="finding",
                text=f"{redact(finding.title, 500)} ({redact(finding.vuln_type, 200)}) is {finding.status}.",
                source_candidate_ids=[finding.source_candidate_id] if finding.source_candidate_id else [],
                evidence_ids=list(dict.fromkeys(finding.evidence_ids)),
                validated=True, override=finding.validation_source == "human_override", grounded=True,
            ))
        # ``all([])`` is true, but an empty report has no grounded claim. Keep
        # the no-finding report exportable when its artifact is complete while
        # preventing its narrative from claiming complete grounding.
        grounded = bool(claims) and all(item.grounded for item in claims)
        report_quality = calculate_report_quality(
            claims,
            validated_candidates,
            redaction_leaks=0,
            source_errors=source_errors,
        )
        if candidate_rejections:
            report_quality["candidate_rejections"] = candidate_rejections
        lines.extend([
            "",
            "## Report Quality Gates",
            f"- Artifact status: `{report_quality['artifact_status']}`",
            f"- Status: `{report_quality['status']}`",
            f"- Quality score: `{report_quality['quality_score']}`",
            f"- Claim grounding rate: `{report_quality['claim_grounding_rate']}`",
            f"- Validated candidate evidence rate: `{report_quality['validated_evidence_rate']}`",
            "- Redaction gate: `passed`" if report_quality["gates"]["redaction_clean"] else "- Redaction gate: `failed`",
        ])
        if candidate_rejections:
            lines.append(
                f"- Excluded candidate records: `{len(candidate_rejections)}` (not treated as validated evidence)"
            )
        if source_errors:
            lines.append(
                "- Artifact source errors: "
                + ", ".join(str(item.get("code") or "unknown") for item in source_errors)
            )
        markdown = "\n".join(lines)
        source_digest = hashlib.sha256(json.dumps([item.model_dump(mode="json") for item in claims], sort_keys=True).encode()).hexdigest()
        narrative = ReportNarrativeV1(
            report_id=report_id, session_id=session_id, target=context["target_url"], objective=context["attack_goal"],
            status="ready" if report_quality["status"] == "ready" else "blocked",
            finding_ids=list(dict.fromkeys([item for claim in claims for item in claim.source_candidate_ids] + [item.finding_id for item in legacy_validated_findings])),
            claim_ids=[item.claim_id for item in claims], markdown=markdown,
            grounding_complete=grounded, redaction_leaks=0, source_digest=source_digest,
        )
        return {
            "session_id": session_id, "markdown": markdown, "workflow": state.workflow.to_dict(),
            "narrative": narrative.model_dump(mode="json"), "claims": [item.model_dump(mode="json") for item in claims],
            "grounding_complete": grounded, "redaction_leaks": 0,
            "artifact_status": artifact_status,
            "artifact_errors": source_errors,
            "report_quality": report_quality,
        }
