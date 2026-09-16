"""Role-scoped reasoning surfaces for the Phase 2 AI-native loop.

This module is intentionally small and side-effect free.  It describes which
registered public capabilities a reasoning role may see; it does not import
tool implementations, create an approval, or execute a tool.  Unknown roles
and unknown tools are denied by default.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping


REASONING_ROLE_SCHEMA_VERSION = "nexus.reasoning.roles.v1"


def _names(*values: str) -> frozenset[str]:
    return frozenset(value.strip() for value in values if value and value.strip())


# These are canonical public registry names.  Aliases are deliberately not
# advertised: accepting an alias at the model boundary would let a capability
# escape the role surface through the legacy resolver.
ROLE_TOOL_ALLOWLISTS: dict[str, frozenset[str]] = {
    "recon_selector": _names(
        "DNS & Subdomain Enumerator", "recon_advanced", "httpx_probe", "naabu_scan",
        "gau_urls", "hakrawler_crawl", "amass_enum", "gowitness_shot", "wayback_scraper",
        "shodan_scanner", "censys_scanner", "github_dorking", "detect_subdomain_takeover",
        "web_crawler", "human_recon_crawl", "browser_extract_surface", "browser_intercept_requests",
        "browser_check_security_headers", "browser_extract_js_secrets", "param_discovery_get",
        "param_discovery_headers", "analyze_js_deep", "misconfiguration_scanner", "asn_ip_mapper",
        "SSL/TLS Analyzer", "ssl_scanner", "API Security Tester", "client_side_security_scanner",
        "mixed_content_scanner", "postmessage_vulnerability_scanner",
    ),
    "vuln_planner": _names(
        "SQL Injection Scanner", "blind_sqli_scanner", "nosql_injection_scanner",
        "ldap_injection_scanner", "xpath_injection_scanner", "XSS & CSRF Detector",
        "dom_xss_scanner", "jsonp_injection_scanner", "html_injection_scanner", "LFI/RFI Scanner",
        "Header Injection Tester", "cors_tester", "graphql_tester", "ssti_tester",
        "ssi_injection_scanner", "open_redirect_scanner", "browser_find_open_redirect",
        "browser_extract_surface",
        "param_discovery_get", "param_discovery_post", "wp_scanner", "dir_bruteforce_scanner",
        "session_management_scanner",
        "test_jwt_weakness", "websocket_security_scanner", "run_nuclei_scan",
        "host_header_injection_scanner", "hpp_scanner", "log_injection_scanner",
        "csv_injection_scanner",
        "prototype_pollution_scanner", "browser_storage_security_scanner", "web_cache_poisoning_scanner",
        "cache_deception_scanner", "http_request_smuggling_scanner",
    ),
    "executor_reasoning": frozenset(),
    "validator_assist": _names(
        "browser_screenshot", "browser_cookie_inspector", "browser_storage_inspector",
        "browser_js_debugger", "browser_check_security_headers", "misconfiguration_scanner",
        "SSL/TLS Analyzer", "analyze_js_deep", "Baca Log Burp Suite", "client_side_security_scanner",
    ),
    "reporter": frozenset(),
    "mentor": frozenset(),
    "browser_operator": _names(
        "browser_workflow_discovery", "stateful_browser_workflow", "business_invariant_evaluator",
        "browser_extract_surface", "browser_intercept_requests", "browser_simulate_form",
        "browser_find_open_redirect", "browser_screenshot", "browser_cookie_inspector",
        "browser_storage_inspector", "browser_js_debugger", "browser_network_modifier",
        "browser_extract_js_secrets", "browser_check_security_headers",
        "browser_storage_security_scanner", "login_automator", "inject_session",
    ),
}

# Refiner is a semantic repair role, not a second surface.  Keep this as a
# separate key so traces can distinguish the repair invocation while ensuring
# its tool vocabulary cannot drift from vuln_planner.
ROLE_TOOL_ALLOWLISTS["refiner"] = ROLE_TOOL_ALLOWLISTS["vuln_planner"]

KNOWN_REASONING_ROLES = frozenset(ROLE_TOOL_ALLOWLISTS)
AUTONOMOUS_TOOL_ROLES = frozenset({"recon_selector", "vuln_planner", "browser_operator"})

DENIED_BY_DEFAULT_TOOLS = _names(
    "Tembak Request HTTP", "csrf_exploit_scanner", "mass_assignment_scanner",
    "http_method_tampering_scanner", "race_condition_scanner", "file_upload_scanner",
    "test_auth_rate_limiting", "command_injection_scanner", "credential_reuse_scanner",
    "insecure_deserialization_scanner", "ssrf_advanced_scanner", "scan_ssrf", "scan_idor",
    "authorization_differential_replay", "access_control_scanner", "idor_uuid_scanner",
    "twofa_bypass_scanner", "credential_stuffing_scanner", "oauth_flow_tester", "xxe_tester",
    "stored_xss_scanner", "password_storage_analyzer", "password_reset_tester", "jwt_tool_analysis",
    "Password Strength Analyzer", "report_new_endpoint",
)


def normalize_role(role: Any) -> str:
    """Normalize a role slug; unknown/empty roles remain denied."""

    value = str(role or "").strip().lower()
    value = re.sub(r"[^a-z0-9_:-]+", "_", value).strip("_:")
    return value if value in KNOWN_REASONING_ROLES else ""


def get_role_tool_allowlist(role: Any) -> frozenset[str]:
    """Return the exact canonical surface for *role*, or an empty surface."""

    normalized = normalize_role(role)
    return ROLE_TOOL_ALLOWLISTS.get(normalized, frozenset())


def role_allows_tool(role: Any, tool_name: Any, *, strict: bool = True) -> bool:
    """Check membership without resolving aliases at the model boundary."""

    candidate = str(tool_name or "").strip()
    if not candidate:
        return False
    allowlist = get_role_tool_allowlist(role)
    if candidate not in allowlist:
        return False
    if not strict:
        return True
    # A canonical name that also appears as an alias is still rejected.  The
    # model must receive the public registry spelling, never an alias.
    try:
        from core.tool_registry import TOOL_NAME_ALIASES

        if candidate in TOOL_NAME_ALIASES:
            return False
    except Exception:
        # Registry discovery is allowed to be unavailable during import-boundary
        # tests; the exact allowlist check remains fail-closed.
        pass
    return True


def validate_role_allowlist(entries: Mapping[str, Iterable[str]] | None = None) -> list[str]:
    """Validate the role matrix against the registry without importing tools.

    The returned strings are stable enough for CI/audit output and make a bad
    config visible at startup rather than silently shrinking a role surface.
    """

    matrix = entries or ROLE_TOOL_ALLOWLISTS
    issues: list[str] = []
    registry_names: set[str] | None = None
    aliases: set[str] = set()
    try:
        # Use AST discovery directly instead of get_tool_registry().  The
        # registry validator calls this function at startup; calling the
        # cached validator again here would recurse through the role check.
        from core.tool_registry import TOOL_NAME_ALIASES, discover_tool_registry

        registry_names = {
            str(item.public_name) for item in discover_tool_registry()
        }
        aliases = {str(item) for item in TOOL_NAME_ALIASES}
    except Exception as exc:
        issues.append(f"registry_unavailable:{type(exc).__name__}")

    for role, tools in matrix.items():
        role_name = str(role or "")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", role_name):
            issues.append(f"invalid_role_name:{role_name}")
        tool_values = {str(item).strip() for item in tools if str(item).strip()}
        if registry_names is not None:
            for tool in sorted(tool_values - registry_names):
                issues.append(f"unknown_tool:{role_name}:{tool}")
        for tool in sorted(tool_values & aliases):
            issues.append(f"alias_leak:{role_name}:{tool}")

    for role in ("executor_reasoning", "reporter", "mentor"):
        if matrix.get(role):
            issues.append(f"zero_tool_role_not_empty:{role}")
    if set(matrix.get("refiner", ())) != set(matrix.get("vuln_planner", ())):
        issues.append("refiner_surface_mismatch:vuln_planner")

    return issues


__all__ = [
    "AUTONOMOUS_TOOL_ROLES",
    "DENIED_BY_DEFAULT_TOOLS",
    "KNOWN_REASONING_ROLES",
    "REASONING_ROLE_SCHEMA_VERSION",
    "ROLE_TOOL_ALLOWLISTS",
    "get_role_tool_allowlist",
    "normalize_role",
    "role_allows_tool",
    "validate_role_allowlist",
]
