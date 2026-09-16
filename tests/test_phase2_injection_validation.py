from __future__ import annotations

from core.detection_validation_v2 import ValidationEngineV2, ValidationPolicyRegistryV2
from core.structured_contract import CandidateFindingV1, ObservationV1, ToolResultV1, result_from_legacy


def _decision(*, title: str, vuln_type: str, subtype: str, test_body: str, repro_body: str, metadata=None):
    observations = [
        ObservationV1(observation_id="base", role="baseline", kind="http_exchange", response_excerpt="safe"),
        ObservationV1(observation_id="test", role="test", kind="http_exchange", response_excerpt=test_body),
        ObservationV1(observation_id="control", role="negative_control", kind="http_exchange", response_excerpt="safe"),
        ObservationV1(observation_id="repro", role="reproduction", kind="http_exchange", response_excerpt=repro_body, metadata={"clean_reproduction": True}),
    ]
    candidate = CandidateFindingV1(
        title=title,
        vuln_type=vuln_type,
        target_url="http://fixture.local/search",
        observation_ids=[item.observation_id for item in observations],
        metadata={"subtype": subtype, "iterations": 2, **(metadata or {})},
    )
    result = ToolResultV1(
        tool_name="fixture_injection",
        target="http://fixture.local/search",
        observations=observations,
        candidate_findings=[candidate],
    )
    return ValidationEngineV2().validate(result)[0]


def test_d4_registry_contains_distinct_injection_policies():
    registry = ValidationPolicyRegistryV2()
    assert registry.resolve("XPath Injection", "xpath").policy_id == "injection.xpath.v2"
    assert registry.resolve("LDAP Authentication Bypass", "ldap").policy_id == "injection.ldap.v2"
    assert registry.resolve("MongoDB NoSQL Injection", "nosql").policy_id == "injection.nosql.v2"


def test_xpath_error_requires_family_specific_clean_reproduction():
    decision = _decision(
        title="XPath Injection",
        vuln_type="xpath_injection",
        subtype="error",
        test_body="XPath syntax error: expected token",
        repro_body="XPath syntax error: expected token",
    )
    assert decision.policy_id == "injection.xpath.v2"
    assert decision.decision == "validated"


def test_ldap_error_in_control_cannot_validate():
    observations = [
        ObservationV1(observation_id="base", role="baseline", response_excerpt="safe"),
        ObservationV1(observation_id="test", role="test", response_excerpt="invalid DN syntax"),
        ObservationV1(observation_id="control", role="negative_control", response_excerpt="LDAP invalid filter"),
        ObservationV1(observation_id="repro", role="reproduction", response_excerpt="invalid DN syntax", metadata={"clean_reproduction": True}),
    ]
    candidate = CandidateFindingV1(
        title="LDAP filter injection",
        vuln_type="ldap_injection",
        target_url="http://fixture.local/search",
        observation_ids=[item.observation_id for item in observations],
        metadata={"subtype": "error", "iterations": 2},
    )
    result = ToolResultV1(tool_name="fixture", target="http://fixture.local/search", observations=observations, candidate_findings=[candidate])
    decision = ValidationEngineV2().validate(result)[0]
    assert decision.policy_id == "injection.ldap.v2"
    assert decision.decision == "inconclusive"
    assert any(item.check_id == "family_error_absent_control" and not item.passed for item in decision.checks)


def test_nosql_bypass_requires_typed_reproduction_and_control():
    decision = _decision(
        title="NoSQL operator injection",
        vuln_type="nosql_injection",
        subtype="bypass",
        test_body="welcome profile",
        repro_body="welcome profile",
        metadata={"bypass_confirmed": True, "family_signal": True},
    )
    assert decision.policy_id == "injection.nosql.v2"
    assert decision.decision == "validated"


def test_legacy_xpath_is_candidate_until_four_role_evidence_exists():
    result = result_from_legacy(
        "xpath_injection_scanner",
        "http://fixture.local/search",
        '{"vulnerabilities":[{"type":"XPath Error Disclosure","severity":"Critical","evidence":"XPath error"}]}',
    )
    decision = ValidationEngineV2().validate(result)[0]
    assert decision.policy_id == "injection.xpath.v2"
    assert decision.decision == "inconclusive"


def test_xpath_title_or_summary_cannot_create_family_signal():
    observations = [
        ObservationV1(observation_id="base", role="baseline", summary="safe", response_excerpt="safe"),
        ObservationV1(observation_id="test", role="test", summary="XPath syntax error candidate", response_excerpt="normal response"),
        ObservationV1(observation_id="control", role="negative_control", summary="safe", response_excerpt="safe"),
        ObservationV1(observation_id="repro", role="reproduction", summary="XPath syntax error candidate", response_excerpt="normal response", metadata={"clean_reproduction": True}),
    ]
    candidate = CandidateFindingV1(
        title="XPath syntax error candidate",
        vuln_type="xpath_injection",
        target_url="http://fixture.local/search",
        observation_ids=[item.observation_id for item in observations],
        metadata={"subtype": "error", "iterations": 2},
    )
    result = ToolResultV1(tool_name="fixture", target="http://fixture.local/search", observations=observations, candidate_findings=[candidate])
    decision = ValidationEngineV2().validate(result)[0]
    assert decision.decision == "inconclusive"
    assert result.candidate_findings[0].status == "inconclusive"
