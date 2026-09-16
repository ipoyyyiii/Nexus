from types import SimpleNamespace

from core.coverage_work_queue import CoverageWorkQueue
from core.target_state import EndpointInfo, TargetState


def test_queue_deduplicates_query_values_and_preserves_provenance():
    state = TargetState(url="http://fixture.local")
    state.endpoints = [EndpointInfo(url="http://fixture.local/search?q=alpha", method="GET")]
    queue = CoverageWorkQueue.from_state(state.url, state)

    queue.add_observation(
        url="http://fixture.local/search?q=beta",
        method="GET",
        source_kind="browser",
        source_ids="obs-browser",
    )

    assert queue.summary()["total"] == 1
    item = queue.items()[0]
    assert item.target_url == "http://fixture.local/search?q="
    assert item.source_kinds == ["endpoint", "browser"]
    assert item.source_ids == ["obs-browser"]


def test_queue_requires_concrete_observed_handoff_and_matches_action_target():
    state = TargetState(url="http://fixture.local")
    state.endpoints = [EndpointInfo(url="http://fixture.local/search", method="GET", parameters=["q"])]
    queue = CoverageWorkQueue.from_state(state.url, state)

    valid = SimpleNamespace(
        target_url="http://fixture.local/search",
        recommended_tool="param_discovery_get",
        input_bindings={"method": "GET", "parameter": "q"},
    )
    item, reason = queue.resolve_action(valid)
    assert reason == ""
    assert item is not None

    generic = SimpleNamespace(
        target_url="http://fixture.local",
        recommended_tool="param_discovery_get",
        input_bindings={"method": "GET"},
    )
    missing, reason = queue.resolve_action(generic)
    assert missing is None
    assert reason.startswith("coverage_work_item_required")


def test_queue_canonicalizes_unmatched_model_trailing_backslash():
    state = TargetState(url="https://fixture.local:8444/benchmark/")
    state.endpoints = [EndpointInfo(url="https://fixture.local:8444/benchmark/", method="GET")]
    queue = CoverageWorkQueue.from_state(state.url, state)

    item, reason = queue.resolve_action(SimpleNamespace(
        endpoint_ref="https://fixture.local:8444/benchmark/\\",
        input_bindings={"method": "GET"},
    ))

    assert reason == ""
    assert item is not None
    assert item.target_url == "https://fixture.local:8444/benchmark/"


def test_queue_transitions_retryable_failures_and_success_durably():
    queue = CoverageWorkQueue("http://fixture.local")
    item = queue.add_observation(url="http://fixture.local/api/items", source_kind="recon")
    assert item is not None

    queue.start(item.work_item_id)
    queue.record_outcome(
        item.work_item_id,
        status="partial",
        tool_run_id="run-timeout",
        error="temporary timeout",
        retryable=True,
    )
    assert queue.items()[0].status == "requeue"
    assert queue.items()[0].attempts == 1
    assert queue.summary()["runnable"] == 1
    assert queue.summary()["unaccounted"] == 1

    queue.start(item.work_item_id)
    queue.record_outcome(
        item.work_item_id,
        status="succeeded",
        tool_run_id="run-success",
        evidence_ids="obs-1",
    )
    assert queue.items()[0].status == "completed"
    assert queue.items()[0].last_tool_run_id == "run-success"
    assert queue.items()[0].evidence_ids == ["obs-1"]
    assert queue.summary()["unresolved"] == 0
    assert queue.summary()["coverage_complete"] is True


def test_queue_stops_retrying_after_max_attempts():
    queue = CoverageWorkQueue("http://fixture.local")
    item = queue.add_observation(url="http://fixture.local/api/items", source_kind="recon")
    assert item is not None
    item.max_attempts = 1
    queue.start(item.work_item_id)
    queue.record_outcome(item.work_item_id, status="failed", retryable=True)
    assert queue.items()[0].status == "failed"
    assert queue.summary()["unresolved"] == 1


def test_dispatch_rejection_is_audited_without_consuming_work_item():
    queue = CoverageWorkQueue("http://fixture.local")
    item = queue.add_observation(
        url="http://fixture.local/api/items",
        source_kind="recon",
    )
    assert item is not None

    queue.record_dispatch_rejection(
        item.work_item_id,
        reason="capability requires explicit approval",
        classification="admission_rejected",
        action_signature="signature-1",
    )

    restored = queue.items()[0]
    summary = queue.summary()
    assert restored.status == "queued"
    assert restored.last_status == "blocked"
    assert restored.last_error == "capability requires explicit approval"
    assert restored.metadata["dispatch_rejection_count"] == 1
    assert restored.metadata["dispatch_rejections"][0]["action_signature"] == "signature-1"
    assert summary["runnable"] == 1
    assert summary["unaccounted"] == 1
    assert summary["accounted"] == 0
    assert summary["unresolved"] == 1


def test_queue_projection_round_trips_through_target_state():
    state = TargetState(url="http://fixture.local")
    queue = CoverageWorkQueue(state.url)
    item = queue.add_observation(
        url="http://fixture.local/orders?id=1",
        method="GET",
        parameter="id",
        source_kind="browser",
        source_ids="observation-1",
    )
    assert item is not None
    queue.start(item.work_item_id)
    queue.record_outcome(
        item.work_item_id,
        status="partial",
        tool_run_id="run-1",
        error="temporary tool timeout",
        retryable=True,
    )

    state.set_coverage_work_items(queue.to_dicts())
    restored = TargetState.from_dict(state.to_dict())
    restored_queue = CoverageWorkQueue.from_state(restored.url, restored)

    assert restored_queue.summary()["total"] == 1
    assert restored_queue.items()[0].status == "requeue"
    assert restored_queue.items()[0].last_tool_run_id == "run-1"


def test_queue_recovers_concrete_locator_from_attack_surface_projection():
    state = TargetState(url="http://fixture.local")
    state.attack_surface = {
        "nodes": [
            {
                "kind": "endpoint",
                "url": "http://fixture.local/api/orders",
                "reference_id": "endpoint-orders",
                "method": "GET",
                "evidence_ids": ["obs-orders"],
            },
            {
                # A parameter node is not an endpoint locator and must not be
                # promoted into a fabricated route.
                "kind": "parameter",
                "url": "order_id",
                "reference_id": "parameter-order-id",
            },
        ]
    }

    queue = CoverageWorkQueue.from_state(state.url, state)

    assert queue.summary()["total"] == 1
    item = queue.items()[0]
    assert item.target_url == "http://fixture.local/api/orders"
    assert item.endpoint_reference_id == "endpoint-orders"
    assert item.evidence_ids == ["obs-orders"]


def test_queue_uses_request_templates_and_nested_browser_locators():
    state = TargetState(url="http://fixture.local")
    state.pages_visited = [{
        "page_id": "page-1",
        "url": "http://fixture.local",
        "metadata": {"links": ["http://fixture.local/catalog?item_id=1"]},
    }]
    snapshot = SimpleNamespace(
        observations=[],
        request_templates=[{
            "template_id": "template-catalog",
            "origin": "http://fixture.local",
            "path_template": "/catalog",
            "method": "GET",
            "parameter_schema": {"properties": {"item_id": {"type": "integer"}}},
        }],
        browser_runs=[],
    )

    queue = CoverageWorkQueue.from_state(state.url, state, snapshot)

    rows = {(item.target_url, item.parameter) for item in queue.items()}
    assert ("http://fixture.local/catalog", "item_id") in rows
    assert ("http://fixture.local/catalog?item_id=", "") in rows
