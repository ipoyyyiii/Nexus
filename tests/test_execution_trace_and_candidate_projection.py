import asyncio

import api


class _Response:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, database, table):
        self.database = database
        self.table = table
        self.filters = []
        self.in_filters = []
        self.ordering = None
        self.limit_value = None

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def in_(self, key, values):
        self.in_filters.append((key, set(values)))
        return self

    def order(self, key, desc=False):
        self.ordering = (key, desc)
        return self

    def limit(self, value):
        self.limit_value = value
        return self

    def execute(self):
        rows = [dict(row) for row in self.database.get(self.table, [])]
        for key, value in self.filters:
            rows = [row for row in rows if row.get(key) == value]
        for key, values in self.in_filters:
            rows = [row for row in rows if row.get(key) in values]
        if self.ordering:
            key, desc = self.ordering
            rows.sort(key=lambda row: str(row.get(key) or ""), reverse=desc)
        if self.limit_value is not None:
            rows = rows[: self.limit_value]
        return _Response(rows)


class _Database:
    def __init__(self, rows):
        self.rows = rows

    def table(self, name):
        return _Query(self.rows, name)


class _Repository:
    def __init__(self, database, candidates, tool_runs):
        self.sb = database
        self._candidates = candidates
        self._tool_runs = tool_runs

    def list_candidates(self, _session_id, status=None, limit=100):
        rows = list(self._candidates)
        if status:
            rows = [row for row in rows if row.get("status") == status]
        return rows[:limit]

    def get_candidate(self, _session_id, candidate_id):
        for row in self._candidates:
            if row.get("candidate_id") == candidate_id:
                return dict(row)
        raise ValueError("Candidate finding not found.")

    def list_runs(self, _session_id, _limit=500):
        return list(self._tool_runs)


class _SessionStore:
    def require(self, _session_id):
        return {"target_url": "https://fixture.local"}


def _complete_fixture():
    candidate = {
        "candidate_id": "candidate-1",
        "session_id": "session-1",
        "title": "Fixture finding",
        "vuln_type": "open_redirect",
        "severity": "medium",
        "target_url": "https://fixture.local/redirect",
        "fingerprint": "fixture-fingerprint",
        "status": "validated",
        "metadata": {"evidence_ids": ["obs-1"]},
    }
    validation_run = {
        "validation_run_id": "validation-1",
        "candidate_id": "candidate-1",
        "decision": "validated",
        "created_at": "2026-09-13T10:02:00Z",
    }
    rows = {
        "reasoning_cycles": [{
            "cycle_id": "cycle-1",
            "session_id": "session-1",
            "cycle_number": 1,
            "status": "succeeded",
            "created_at": "2026-09-13T10:00:00Z",
        }],
        "reasoning_hypotheses": [{
            "hypothesis_id": "hyp-1",
            "cycle_id": "cycle-1",
            "session_id": "session-1",
            "claim": "The redirect parameter may be controllable.",
        }],
        "reasoning_actions": [{
            "action_id": "action-1",
            "cycle_id": "cycle-1",
            "session_id": "session-1",
            "action_type": "run_read_only",
            "tool_name": "httpx_probe",
            "status": "completed",
            "metadata": {
                "ai_dispatch_expected": True,
                "dispatch_outcome": {"status": "succeeded", "tool_run_id": "run-1"},
            },
            "created_at": "2026-09-13T10:00:01Z",
        }],
        "reasoning_decisions": [{
            "decision_id": "decision-1",
            "cycle_id": "cycle-1",
            "session_id": "session-1",
        }],
        "reasoning_evidence_gaps": [],
        "reasoning_stop_conditions": [],
        "model_action_traces": [{
            "trace_id": "model-trace-1",
            "cycle_id": "cycle-1",
            "session_id": "session-1",
            "valid": True,
            "created_at": "2026-09-13T10:00:02Z",
        }],
        "reasoning_model_calls": [{
            "call_id": "model-call-1",
            "cycle_id": "cycle-1",
            "session_id": "session-1",
            "status": "succeeded",
            "created_at": "2026-09-13T10:00:03Z",
        }],
        "reasoning_branches": [],
        "reasoning_branch_transitions": [],
        "reasoning_adaptations": [],
        "observations": [{
            "observation_id": "obs-1",
            "session_id": "session-1",
            "tool_run_id": "run-1",
            "summary": "Observed a redirect response.",
        }],
        "candidate_evidence": [{
            "candidate_id": "candidate-1",
            "observation_id": "obs-1",
        }],
        "validation_runs": [validation_run],
        "validation_checks": [{
            "validation_run_id": "validation-1",
            "check_name": "reproduction",
            "passed": True,
        }],
        "validation_traces_v2": [{
            "trace_id": "validation-trace-1",
            "validation_run_id": "validation-1",
            "candidate_id": "candidate-1",
            "decision": "validated",
            "checks": [{"passed": True}],
            "created_at": "2026-09-13T10:03:00Z",
        }],
    }
    tool_runs = [{
        "tool_run_id": "run-1",
        "session_id": "session-1",
        "tool_name": "httpx_probe",
        "category": "recon",
        "status": "succeeded",
        "created_at": "2026-09-13T10:00:04Z",
    }]
    return _Database(rows), [candidate], tool_runs


def test_execution_trace_projects_all_durable_ledgers_and_canonical_ids(monkeypatch):
    database, candidates, tool_runs = _complete_fixture()
    monkeypatch.setattr(api, "structured_repository", _Repository(database, candidates, tool_runs))
    monkeypatch.setattr(api, "session_store", _SessionStore())

    trace = asyncio.run(api.get_execution_trace("session-1", True))

    assert trace["cycle_count"] == 1
    assert trace["action_count"] == 1
    assert trace["counts"] == {
        "reasoning_cycles": 1,
        "reasoning_model_calls": 1,
        "model_action_traces": 1,
        "reasoning_actions": 1,
        "dispatch_outcomes": 1,
        "tool_runs": 1,
        "candidates": 1,
        "validation_runs": 1,
        "validation_checks": 1,
        "validation_traces": 1,
        "observations": 1,
        "candidate_evidence_links": 1,
    }
    assert trace["integrity"]["status"] == "complete"
    projected = trace["candidates"][0]
    assert projected["evidence_ids"] == ["obs-1"]
    assert projected["validation_run_id"] == "validation-1"
    assert projected["effective_status"] == "validated"
    assert projected["integrity"]["canonical_validation"] is True
    assert trace["dispatch_outcomes"][0]["outcome"]["status"] == "succeeded"


def test_candidate_route_exposes_projection_fields_and_validation_rows(monkeypatch):
    database, candidates, tool_runs = _complete_fixture()
    monkeypatch.setattr(api, "structured_repository", _Repository(database, candidates, tool_runs))
    monkeypatch.setattr(api, "session_store", _SessionStore())

    response = asyncio.run(api.list_candidate_findings("session-1", None, 100, True))

    candidate = response["candidates"][0]
    assert candidate["evidence_ids"] == ["obs-1"]
    assert candidate["validation_run_id"] == "validation-1"
    assert response["projection"]["status"] == "ok"

    validation = asyncio.run(api.get_candidate_validation("session-1", "candidate-1", True))
    assert validation["candidate"]["validation_run_id"] == "validation-1"
    assert validation["validations"][0]["validation_run_id"] == "validation-1"
    assert validation["validation_checks"][0]["passed"] is True
    assert validation["validation_traces"][0]["trace_id"] == "validation-trace-1"
    assert validation["integrity"]["status"] == "ok"


def test_validated_status_with_missing_foreign_keys_is_explicitly_inconclusive(monkeypatch):
    candidate = {
        "candidate_id": "candidate-broken",
        "session_id": "session-1",
        "title": "Status-only finding",
        "vuln_type": "xss",
        "status": "validated",
        "metadata": {
            "evidence_ids": ["obs-not-persisted"],
            "validation_run_id": "validation-not-persisted",
        },
    }
    database = _Database({
        "observations": [],
        "candidate_evidence": [],
        "validation_runs": [],
        "validation_checks": [],
        "validation_traces_v2": [],
    })
    repository = _Repository(database, [candidate], [])
    monkeypatch.setattr(api, "structured_repository", repository)
    monkeypatch.setattr(api, "session_store", _SessionStore())

    response = asyncio.run(api.list_candidate_findings("session-1", None, 100, True))
    projected = response["candidates"][0]
    codes = {item["code"] for item in projected["integrity"]["errors"]}

    assert projected["evidence_ids"] == ["obs-not-persisted"]
    assert projected["validation_run_id"] == "validation-not-persisted"
    assert projected["effective_status"] == "integrity_error"
    assert projected["integrity"]["status"] == "error"
    assert {
        "missing_evidence_reference",
        "candidate_evidence_link_missing",
        "validation_run_missing",
        "validated_candidate_missing_canonical_validation",
    }.issubset(codes)
    assert response["projection"]["status"] == "partial"
