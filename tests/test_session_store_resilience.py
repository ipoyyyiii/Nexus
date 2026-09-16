from __future__ import annotations

from types import SimpleNamespace

from core.session_store import SessionStore


class _Query:
    def __init__(self, response, *, fail_once=False):
        self.response = response
        self.fail_once = fail_once
        self.calls = 0

    def select(self, *_args, **_kwargs):
        return self

    def update(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def execute(self):
        self.calls += 1
        if self.fail_once and self.calls == 1:
            raise TimeoutError("read operation timed out")
        return self.response


class _Supabase:
    def __init__(self, response, *, fail_once=False):
        self.query = _Query(response, fail_once=fail_once)

    def table(self, _name):
        return self.query


def test_load_state_retries_one_transient_read_and_returns_fresh_state():
    session_id = "11111111-1111-1111-1111-111111111111"
    response = SimpleNamespace(data=[{
        "target_state": {},
        "target_url": "http://fixture.local",
        "attack_goal": "map the target",
    }])
    supabase = _Supabase(response, fail_once=True)

    state = SessionStore(supabase).load_state(session_id)

    assert state.url == "http://fixture.local"
    assert state.goal == "map the target"
    assert supabase.query.calls == 2


def test_load_state_stays_fail_closed_after_persistent_read_timeout():
    session_id = "22222222-2222-2222-2222-222222222222"
    response = SimpleNamespace(data=[])
    supabase = _Supabase(response, fail_once=True)
    supabase.query.response = None

    # Make every attempt fail, rather than returning an empty state.
    def always_timeout():
        supabase.query.calls += 1
        raise TimeoutError("read operation timed out")

    supabase.query.execute = always_timeout

    try:
        SessionStore(supabase).load_state(session_id)
    except TimeoutError:
        pass
    else:
        raise AssertionError("persistent state read must not return stale success")

    assert supabase.query.calls == 3
