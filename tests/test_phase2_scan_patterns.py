from __future__ import annotations

import json

from core.ajax_spider import (
    AjaxEventV1,
    ajax_event_fingerprint,
    plan_ajax_events,
    rank_ajax_events,
)
from core.attack_policy import AttackPolicyV1, allows, budget_for, load_attack_policy
from core.insertion_points import (
    InsertionPointV1,
    build_test_value,
    enumerate_insertion_points,
)
from core.mission_plan import (
    build_mission_plan,
    diff_mission_plan,
)
from core.passive_rules import (
    PASSIVE_RULES,
    run_passive_rules,
    wait_for_quiescence,
)
from core.scan_context import (
    ScanContextV1,
    build_scan_context,
    scan_context_contains,
    scan_context_digest,
)
from core.scan_policy import (
    apply_scan_policy_row,
    enforce_at_dispatch,
    load_scan_policy,
)
from core.session_rules import (
    attach_session_to_kwargs,
    resolve_session_for_recon,
)
from core.tech_wiring import (
    wire_technology_to_policy,
    wiring_allows,
)
from engines.oob_engine import (
    OOBEngine,
    OobLedgerV1,
)


def test_scan_context_is_port_and_host_bounded_with_deny_precedence():
    context = build_scan_context(
        "http://app.test:8080/",
        "session-1",
        {
            "is_local_lab": True,
            "allowed_hosts": ["app.test", ".app.test"],
            "allowed_ports": [8080],
            "denied_hosts": ["admin.app.test"],
        },
    )
    assert context.is_local_lab is True
    assert scan_context_contains(context, "http://app.test:8080/api") == "http://app.test:8080/api"
    assert scan_context_contains(context, "http://api.app.test:8080/api") == "http://api.app.test:8080/api"
    assert scan_context_contains(context, "http://admin.app.test:8080/api") == ""
    assert scan_context_contains(context, "http://app.test:8081/api") == ""
    assert scan_context_contains(context, "https://app.test:8080/api") == ""
    assert scan_context_digest(context) == context.digest
    assert context.to_dict()["allowed_ports"] == [8080]


def test_attack_policy_is_bounded_and_never_enables_dangerous_categories():
    policy = load_attack_policy({"attack_policy": {"strength": "high", "max_requests_per_endpoint": 12}})
    assert isinstance(policy, AttackPolicyV1)
    assert budget_for(policy, "scan_sql_injection") == 12
    assert budget_for(policy, "graphql_tester") == 12
    assert budget_for(policy, "command_injection_mutation") == 0
    assert allows(policy, "dos") is False
    assert allows(policy, "mutation") is False


def test_insertion_points_cover_locations_and_build_without_sending():
    points = enumerate_insertion_points(
        {
            "url": "https://app.test/api/{user_id}?q=old",
            "method": "POST",
            "operation_id": "op-1",
        },
        [
            {"name": "user_id", "location": "path"},
            {"name": "q", "location": "query"},
            {"name": "email", "location": "form"},
            {"name": "X-Test", "location": "header"},
            {"name": "sid", "location": "cookie"},
            {"name": "payload", "location": "json"},
        ],
        [],
    )
    locations = {point.location for point in points}
    assert {"path", "query", "body_form", "header", "cookie", "body_json"}.issubset(locations)
    path = next(point for point in points if point.location == "path")
    path_url, path_headers = build_test_value(path, "42")
    assert path_url == "https://app.test/api/42?q=old"
    assert path_headers == {}
    header = next(point for point in points if point.location == "header")
    _, headers = build_test_value(header, "safe")
    assert headers == {"X-Test": "safe"}
    body = next(point for point in points if point.location == "body_json")
    body_value, body_headers = build_test_value(body, "marker")
    assert body_value == {"payload": "marker"}
    assert body_headers["Content-Type"] == "application/json"


def test_passive_rules_are_observations_and_cookie_parsing_handles_all_cookies():
    assert len(PASSIVE_RULES) == 10
    findings = run_passive_rules(
        "https://app.test/login?token=redacted",
        {
            "Set-Cookie": ["sid=one; Path=/", "pref=two; Secure; HttpOnly; SameSite=Lax"],
            "Server": "example/1.0",
            "Access-Control-Allow-Origin": "*",
        },
        {"sensitive": True},
        "obs-1",
        "src-1",
    )
    rule_ids = {item.rule_id for item in findings}
    assert {"missing-csp", "missing-hsts", "missing-xfo", "cookie-httponly", "cookie-secure", "cookie-samesite", "sensitive-query-param", "server-banner", "cache-control-missing", "cors-wildcard"}.issubset(rule_ids)
    assert all(item.observation_id == "obs-1" and item.source_id == "src-1" for item in findings)
    assert all(item.to_dict()["status"] == "observed" for item in findings)
    assert wait_for_quiescence([{"url": "https://app.test"}], 1000, 1000) == {
        "settled": True,
        "waited_ms": 0,
        "capture_count": 1,
    }


def test_ajax_frontier_deduplicates_and_prioritizes_xhr_api_and_graphql():
    events = plan_ajax_events(
        {
            "url": "https://app.test/",
            "links": ["https://app.test/about", "https://app.test/api/users"],
            "buttons": [{"text": "Open", "url": "https://app.test/dashboard"}],
            "forms": [{"action": "https://app.test/search", "method": "GET"}],
        },
        [
            {"url": "https://app.test/graphql", "method": "POST", "type": "xhr"},
            {"url": "https://app.test/api/users", "method": "GET", "type": "fetch"},
        ],
        0,
        max_events=20,
    )
    assert events
    assert events[0].url in {"https://app.test/graphql", "https://app.test/api/users"}
    assert len({ajax_event_fingerprint(event) for event in events}) == len(events)
    assert rank_ajax_events(events)[0].event_id == events[0].event_id
    assert all(isinstance(event, AjaxEventV1) for event in events)


def test_technology_wiring_applies_seed_rules_and_never_promotes_findings():
    wirings = wire_technology_to_policy(
        [
            {"fingerprint_id": "fp-php", "family": "runtime", "name": "PHP", "status": "supported", "confidence": "high"},
            {"fingerprint_id": "fp-node", "family": "framework", "name": "React", "status": "supported", "confidence": "high"},
            {"fingerprint_id": "fp-waf", "family": "waf", "name": "Cloudflare", "status": "supported", "confidence": "high"},
        ],
        [{"public_name": "ssti_tester"}, {"public_name": "xxe_tester"}],
    )
    assert len(wirings) == 3
    assert wiring_allows(wirings, "ssti_tester", "ssti") == (False, "tech_excluded")
    assert wiring_allows(wirings, "xxe_tester", "xxe")[0] is False
    assert all("validated" not in item.to_dict() for item in wirings)


def test_session_directive_is_explicit_and_does_not_copy_secrets():
    assert resolve_session_for_recon("https://app.test").action == "anonymous"
    assert resolve_session_for_recon("app.test", "session-1").action == "require_refresh"
    assert resolve_session_for_recon("app.test", "session-1", "identity-1", "auth-1").action == "attach"
    assert resolve_session_for_recon("app.test", "expired-session", "identity-1", "auth-1").action == "block_expired"
    output, directive = attach_session_to_kwargs(
        "app.test",
        {
            "session_id": "session-1",
            "identity_id": "identity-1",
            "auth_context_id": "auth-1",
            "headers": {"Authorization": "secret"},
            "cookies": {"sid": "secret"},
        },
    )
    assert directive.action == "attach"
    assert "headers" not in output and "cookies" not in output
    assert output["session"]["header_names"] == ["Authorization"]
    assert output["session"]["cookie_names"] == ["sid"]


def test_mission_plan_has_parent_link_and_delta_retests_existing_surface():
    first = build_mission_plan(
        "https://app.test",
        {"context_id": "sctx-1"},
        {"policy_id": "apol-1"},
        {"policy_id": "spol-1"},
        ["web_crawler"],
        ["GET https://app.test/", "GET https://app.test/a"],
    )
    second = build_mission_plan(
        "https://app.test",
        {"context_id": "sctx-1"},
        {"policy_id": "apol-1"},
        {"policy_id": "spol-1"},
        ["web_crawler", "httpx_probe"],
        ["GET https://app.test/", "GET https://app.test/b"],
        parent_mission_id=first.mission_id,
    )
    delta = diff_mission_plan(first, second)
    assert second.parent_mission_id == first.mission_id
    assert "GET https://app.test/b" in delta.added_endpoints
    assert "GET https://app.test/a" in delta.removed_endpoints
    assert "GET https://app.test/" in delta.retested
    assert delta.to_dict()["digest"]


def test_scan_policy_precedence_and_dispatch_recheck():
    policy = load_scan_policy({"scan_policy": {"max_runs": 2, "lane_allows": {"historical": False}}})
    blocked = apply_scan_policy_row({"tool_name": "wayback_scraper", "lane": "historical", "provider": True, "provider_enabled": True}, policy)
    assert blocked["reason"] == "scan_policy_lane_disabled"
    approved = apply_scan_policy_row({"tool_name": "httpx_probe", "lane": "perimeter"}, policy)
    assert approved["reason"] == "eligible"
    assert enforce_at_dispatch({"tool_name": "httpx_probe", "lane": "perimeter"}, {"attempted": 2}, policy) == (False, "scan_policy_budget_exhausted")
    assert enforce_at_dispatch({"tool_name": "httpx_probe", "lane": "perimeter"}, {"attempted": 1}, policy) == (True, "eligible")


def test_oob_matching_requires_an_exact_token_across_nested_adapter_fields():
    engine = object.__new__(OOBEngine)
    interactions = [
        {"protocol": "dns", "q": "ssrf-ab12.example.test"},
        {"protocol": "dns", "q": "ssrf-ab123.example.test"},
        {"protocol": "http", "raw": "GET /prefix-ssrf-ab12-suffix HTTP/1.1"},
        {"protocol": "http", "http": {"request": "GET /ssrf-ab12 HTTP/1.1"}},
    ]
    matches = engine._find_matches("ssrf-ab12", interactions)
    assert matches == [interactions[0], interactions[3]]


def test_oob_ledger_is_typed_redacted_and_budget_bounded():
    engine = object.__new__(OOBEngine)
    engine.domain = "callbacks.example"
    assert engine.budget_for("ssrf") == 8
    assert engine.budget_for("log4j") == 5
    assert engine.budget_for("rce") == 6
    ledger = OobLedgerV1(
        correlation_id="ssrf-ab12",
        callback_domain="ssrf-ab12.callbacks.example",
        vuln_type="ssrf",
        status="correlated",
        matched_count=1,
        target_attributed=True,
        interaction_digests=("digest-1",),
        injection_attempts=8,
        protocols_seen=("dns",),
    )
    output = ledger.to_dict()
    assert output["status"] == "correlated"
    assert output["interaction_digests"] == ["digest-1"]
    assert output["protocols_seen"] == ["dns"]
    assert "raw" not in output


def test_blind_ssrf_runs_clean_control_and_fresh_reproduction(monkeypatch):
    import importlib
    import types
    oob_module = importlib.import_module("engines.oob_engine")

    engine = object.__new__(OOBEngine)
    engine.domain = "callbacks.example"
    engine._ensure_interactsh_session = lambda: None
    payloads = iter([
        {
            "correlation_id": "ssrf-primary",
            "callback_url": "http://ssrf-primary.callbacks.example",
            "header_payloads": {"X-Test": "ssrf-primary.callbacks.example"},
        },
        {
            "correlation_id": "ssrf-control",
            "callback_url": "http://ssrf-control.callbacks.example",
            "header_payloads": {"X-Test": "ssrf-control.callbacks.example"},
        },
        {
            "correlation_id": "ssrf-repro",
            "callback_url": "http://ssrf-repro.callbacks.example",
            "header_payloads": {"X-Test": "ssrf-repro.callbacks.example"},
        },
    ])
    engine.build_ssrf_payload = lambda: next(payloads)
    engine.budget_for = lambda *_args, **_kwargs: 1

    def poll_logs(correlation_id, **_kwargs):
        if correlation_id == "ssrf-primary":
            return {
                "status": "vulnerable", "found": True,
                "correlation_status": "correlated", "target_attributed": True,
                "stale_callback": False, "poll_duration": 0.1,
                "interactions": [{"protocol": "http"}],
                "oob_ledger": {"correlation_id": correlation_id, "status": "correlated"},
                "poc_details": {},
            }
        if correlation_id == "ssrf-control":
            return {
                "status": "secure", "found": False,
                "correlation_status": "missing", "target_attributed": False,
                "stale_callback": False, "poll_duration": 0.1,
                "oob_ledger": {"correlation_id": correlation_id, "status": "missing"},
            }
        return {
            "status": "vulnerable", "found": True,
            "correlation_status": "correlated", "target_attributed": True,
            "stale_callback": False, "poll_duration": 0.1,
            "interactions": [{"protocol": "http"}],
            "oob_ledger": {"correlation_id": correlation_id, "status": "correlated"},
            "poc_details": {},
        }

    engine.poll_logs = poll_logs
    monkeypatch.setattr(
        oob_module.requests,
        "get",
        lambda *_args, **_kwargs: types.SimpleNamespace(status_code=200),
    )

    result = engine.test_blind_ssrf("http://fixture.local/", params="url")

    assert result["found"] is True
    assert result["control_status"] == "clean"
    assert result["control_without_callback"] is True
    assert result["reproduction_status"] == "fresh"
    assert result["reproduction_target_attributed"] is True
    assert result["oob_ledger"]["control_correlation_id"] == "ssrf-control"
