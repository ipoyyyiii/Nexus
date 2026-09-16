from __future__ import annotations

import pytest

from core.detection_validation_repository import DetectionValidationRepository
from core.workflow_models import WorkflowState
from core.workflow_report import WorkflowReport, calculate_report_quality
from tools.report_export import ReportExporter, ReportNotReadyError


class _Sessions:
    def __init__(self, state: WorkflowState | None = None):
        self.state = state or WorkflowState()

    def require(self, _session_id: str):
        return {"target_url": "http://fixture.local", "attack_goal": "evaluate fixture"}

    def load_state(self, _session_id: str):
        return type("State", (), {"workflow": self.state})()


class _Structured:
    sb = object()

    def __init__(self, candidates=None, *, list_error: Exception | None = None):
        self.candidates = list(candidates or [])
        self.list_error = list_error

    def list_candidates(self, _session_id: str):
        if self.list_error:
            raise self.list_error
        return list(self.candidates)

    def has_durable_candidate_evidence(self, _session_id, _candidate_id, evidence_ids):
        return bool(evidence_ids)


class _SupabaseMarker:
    def table(self, _table_name):
        return None


def _projected_candidate(**overrides):
    candidate = {
        "candidate_id": "candidate-1",
        "status": "validated",
        "title": "Validated fixture finding",
        "vuln_type": "open_redirect",
        "severity": "medium",
        "evidence_ids": ["obs-1"],
        "validation_run_id": "validation-1",
        "integrity": {
            "status": "ok",
            "canonical_validation": True,
            "errors": [],
        },
    }
    candidate.update(overrides)
    return candidate


def test_workflow_report_rejects_canonical_validation_using_stale_evidence(monkeypatch):
    candidate = _projected_candidate()
    structured = _Structured([candidate])
    structured.sb = _SupabaseMarker()

    monkeypatch.setattr(
        "core.workflow_report.StructuredRepository",
        lambda _sessions: structured,
    )
    monkeypatch.setattr(
        DetectionValidationRepository,
        "has_successful_canonical_validation",
        lambda _self, _candidate_id: True,
    )
    monkeypatch.setattr(
        DetectionValidationRepository,
        "list_traces",
        lambda _self, _candidate_id, limit=100: [{
            "decision": "validated",
            "evidence_ids": ["obs-old"],
        }],
    )

    report = WorkflowReport(_Sessions()).generate("session-1")

    assert report["claims"] == []
    assert report["report_quality"]["status"] == "review_required"
    assert report["report_quality"]["candidate_rejections"][0]["code"] == "candidate_validation_stale_or_incomplete"
    assert report["artifact_status"] == "complete"


def test_workflow_report_marks_repository_failure_as_incomplete_artifact(monkeypatch):
    structured = _Structured(list_error=RuntimeError("database temporarily unavailable"))
    monkeypatch.setattr(
        "core.workflow_report.StructuredRepository",
        lambda _sessions: structured,
    )

    report = WorkflowReport(_Sessions()).generate("session-1")

    assert report["artifact_status"] == "incomplete"
    assert report["report_quality"]["artifact_status"] == "incomplete"
    assert report["report_quality"]["gates"]["artifact_complete"] is False
    assert "candidate_source_unavailable" in report["markdown"]
    assert "nexus-report-artifact-status: incomplete" in report["markdown"]


def test_quality_uses_top_level_candidate_evidence_and_keeps_empty_report_non_ready():
    from core.structured_contract import ReportClaimV1

    claim = ReportClaimV1(
        report_id="report-1",
        claim_type="finding",
        text="validated fixture finding",
        evidence_ids=["obs-1"],
        validated=True,
        grounded=True,
    )
    quality = calculate_report_quality(
        [claim],
        [_projected_candidate()],
    )
    assert quality["status"] == "ready"
    assert quality["validated_evidence_rate"] == 1.0

    empty = calculate_report_quality([], [], source_errors=[])
    assert empty["status"] == "review_required"
    assert empty["artifact_status"] == "complete"
    assert empty["gates"]["artifact_complete"] is True


def test_export_rejects_status_only_current_candidate():
    data = {
        "target": "http://fixture.local",
        "findings": [{
            "candidate_id": "candidate-status-only",
            "status": "validated",
            "title": "Claimed finding",
            "severity": "high",
            "metadata": {"evidence_ids": ["obs-claimed-only"]},
        }],
    }

    with pytest.raises(ReportNotReadyError) as raised:
        ReportExporter().export(data, "md")

    assert raised.value.code == "report_not_ready"
    assert raised.value.details["reason"] == "finding_proof_incomplete"


def test_export_rejects_incomplete_artifact_marker_for_every_format():
    exporter = ReportExporter()
    data = {
        "report": "<!-- nexus-report-artifact-status: incomplete -->\n# unavailable",
        "findings": [],
    }

    for report_format in ("md", "pdf", "docx"):
        with pytest.raises(ReportNotReadyError):
            exporter.export(data, report_format)


def test_complete_empty_report_remains_exportable_without_claiming_findings():
    report = "<!-- nexus-report-artifact-status: complete -->\n# No findings observed\n"

    exported = ReportExporter().export({"report": report, "findings": []}, "md")

    assert exported.content == report


def test_legacy_finding_export_remains_backward_compatible_when_evidence_exists():
    exported = ReportExporter().export({
        "target": "http://fixture.local",
        "findings": [{
            "name": "Legacy header disclosure",
            "severity": "Low",
            "status": "validated",
            "evidence_ids": ["legacy-observation"],
            "description": "Legacy caller supplied an evidence-backed finding.",
        }],
    }, "markdown")

    assert "Legacy header disclosure" in exported.content
    assert "Total Findings:** 1" in exported.content


def test_open_candidate_is_not_rendered_as_a_severity_finding():
    exported = ReportExporter().export({
        "target": "http://fixture.local",
        "findings": [{
            "candidate_id": "candidate-open",
            "status": "inconclusive",
            "title": "Unproven candidate",
            "severity": "critical",
            "evidence_ids": ["obs-1"],
        }],
    }, "md")

    assert "Total Findings:** 0" in exported.content
    assert "Unproven candidate" not in exported.content


def test_explicit_report_quality_block_does_not_block_complete_no_finding_export():
    report = "<!-- nexus-report-artifact-status: complete -->\n# Assessment complete\n"

    exported = ReportExporter().export({
        "report": report,
        "findings": [],
        "report_quality": {
            "status": "review_required",
            "artifact_status": "complete",
        },
    }, "md")

    assert exported.content == report
