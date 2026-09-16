"""Lock the Phase 2 reasoning-role surfaces from docs/PHASE2_PLAN_RATA_KANAN.md §5.6."""

from core.reasoning_roles import (
    ROLE_TOOL_ALLOWLISTS,
    get_role_tool_allowlist,
    role_allows_tool,
    validate_role_allowlist,
)
from core.tool_registry import TOOL_NAME_ALIASES


def test_role_allowlist_only_registry_names():
    from core.tool_registry import discover_tool_registry

    registry_names = {item.public_name for item in discover_tool_registry()}
    for role, allowed in ROLE_TOOL_ALLOWLISTS.items():
        for name in allowed:
            assert name in registry_names, f"role '{role}' lists unknown tool '{name}'"


def test_role_no_alias_leak():
    for role, allowed in ROLE_TOOL_ALLOWLISTS.items():
        for name in allowed:
            assert name not in TOOL_NAME_ALIASES, (
                f"role '{role}' must use canonical name, not alias '{name}'"
            )


def test_reporter_mentor_executor_empty():
    for role in ("reporter", "mentor", "executor_reasoning"):
        assert get_role_tool_allowlist(role) == frozenset(), (
            f"role '{role}' must have an empty allowlist"
        )


def test_no_cleanup_leak_in_autonomous_roles():
    from core.tool_registry import discover_tool_registry

    cleanup_tools = {
        item.public_name for item in discover_tool_registry()
        if item.requires_cleanup
    }
    for role in ("recon_selector", "vuln_planner", "validator_assist"):
        leaked = set(get_role_tool_allowlist(role)) & cleanup_tools
        assert not leaked, f"role '{role}' leaks cleanup tools: {sorted(leaked)}"


def test_runtime_rejects_cross_role_tool():
    # vuln_planner must not reach browser-only tools and vice versa.
    assert not role_allows_tool("vuln_planner", "browser_simulate_form")
    assert not role_allows_tool("browser_operator", "Tembak Request HTTP")
    # Unknown roles are denied by default.
    assert not role_allows_tool("not_a_role", "httpx_probe")
    assert get_role_tool_allowlist("not_a_role") == frozenset()


def test_role_allowlist_validator_clean():
    assert validate_role_allowlist() == []
