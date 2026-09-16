import api


class _RecordingRepository:
    def __init__(self):
        self.events = []

    def append_event(self, event):
        self.events.append(event)
        return event


class _FailingRepository:
    def append_event(self, _event):
        raise AssertionError("the process-global repository must not be used")


def test_phase1_acceptance_uses_worker_repository_when_injected(monkeypatch):
    worker_repository = _RecordingRepository()
    monkeypatch.setattr(api, "durable_execution_repository", _FailingRepository())

    result = api._persist_phase1_acceptance(
        session_id="session-1",
        job_id="job-1",
        acceptance={"status": "fail", "gate": "1F"},
        repository=worker_repository,
    )

    assert result is None
    assert len(worker_repository.events) == 1
    event = worker_repository.events[0]
    assert event.event_type == "phase1_acceptance_evaluated"
    assert event.session_id == "session-1"
    assert event.job_id == "job-1"


def test_phase1_acceptance_keeps_legacy_singleton_fallback():
    repository = _RecordingRepository()
    original = api.durable_execution_repository
    api.durable_execution_repository = repository
    try:
        result = api._persist_phase1_acceptance(
            session_id="session-1",
            job_id="job-1",
            acceptance={"status": "fail"},
        )
    finally:
        api.durable_execution_repository = original

    assert result is None
    assert len(repository.events) == 1
