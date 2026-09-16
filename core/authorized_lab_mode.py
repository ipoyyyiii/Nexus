"""Bounded unattended approval for explicitly authorized local lab suites.

This is intentionally narrower than auto-pilot. A session must already have
an explicit authorization confirmation and the job target must match one exact
allowlisted lab origin. This scope may auto-approve only the configured
bounded detector set; state-changing or high-risk actions still use the normal
exact approval checkpoint.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping, Optional
from urllib.parse import urlsplit

from core.config_loader import get_config
from core.execution_contract import stable_digest


_URL_RE = re.compile(r"https?://[^\s)\]}>'\"]+", re.IGNORECASE)
_MUTATING_ACTION_RE = re.compile(
    r"\b(?:delete|drop|truncate|destroy|shutdown|wipe|format|"
    r"denial[- ]of[- ]service|\bdos\b|credential[ -]?stuffing|"
    r"password[ -]?spray|reverse[ -]?shell|"
    r"persistence|exfiltrat(?:e|ion)|ransom|upload)\b",
    re.IGNORECASE,
)
_BRUTE_FORCE_RE = re.compile(r"\bbrute[ -]?force\b", re.IGNORECASE)
_CREDENTIAL_BRUTE_FORCE_RE = re.compile(
    r"\b(?:(?:credential|password|account|user)s?|login|auth(?:entication)?)[ -]?"
    r"brute[ -]?force\b"
    r"|\bbrute[ -]?force[ -]?"
    r"(?:(?:credential|password|account|user)s?|login|auth(?:entication)?)\b",
    re.IGNORECASE,
)
_DIRECTORY_ENUMERATION_RE = re.compile(
    r"\b(?:directory|directories|dir|path)\s+brute[ -]?force\b"
    r"|\bbrute[ -]?force\s+(?:directory|directories|dir|path)\b",
    re.IGNORECASE,
)


def _has_mutating_action_signal(action: str, context_text: str) -> bool:
    """Reject risky language without blocking directory enumeration."""
    combined = f"{action} {context_text}"
    if _MUTATING_ACTION_RE.search(combined):
        return True
    if _CREDENTIAL_BRUTE_FORCE_RE.search(combined):
        return True
    # Retain the conservative generic brute-force rejection for other actions,
    # except the explicitly named read-only directory enumerator.
    return bool(
        _BRUTE_FORCE_RE.search(combined)
        and not _DIRECTORY_ENUMERATION_RE.search(combined)
    )


@dataclass(frozen=True)
class LocalLabPreapproval:
    approved: bool
    reason: str
    target_origin: str = ""
    preapproval_id: str = ""
    source: str = "none"


def normalize_origin(value: str) -> str:
    """Normalize to scheme/host/port; paths never widen authorization."""
    try:
        parsed = urlsplit(str(value).strip())
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return ""
        scheme = parsed.scheme.lower()
        host = parsed.hostname.lower().rstrip(".")
        port = parsed.port or (443 if scheme == "https" else 80)
        return f"{scheme}://{host}:{port}"
    except (TypeError, ValueError):
        return ""


def _settings(config: Optional[Mapping[str, Any]] = None) -> Mapping[str, Any]:
    source = config if config is not None else get_config()
    return source.get("authorized_local_lab_mode", {}) or {}


def _is_local_lab_hostname(hostname: str) -> bool:
    """Identify local fixture hostnames without weakening safety policy.

    This mirrors ``core.recon_orchestrator._is_local_lab_target`` at the
    hostname level so the preapproval gate and the recon/safety gates share
    one definition of "local". IP literals are checked via the stdlib to
    avoid hand-rolled octet parsing.
    """
    import ipaddress as _ipaddress

    host = str(hostname or "").lower().rstrip(".")
    if not host:
        return False
    if host in {"localhost", "host.docker.internal"} or "." not in host:
        return True
    if host.endswith((".local", ".test", ".internal", ".invalid")):
        return True
    try:
        address = _ipaddress.ip_address(host)
    except ValueError:
        return False
    return bool(
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
    )


def _scope_allows_private_lab(
    session_context: Mapping[str, Any] | None,
    hostname: str,
) -> bool:
    """Require the session's explicit private-scope opt-in for a lab host.

    The preapproval gate used to accept any allowlisted lab origin while the
    safety kernel and recon mission required an explicit session rule carrying
    ``allow_private: true``. That split produced half-authorized runs: the
    job log claimed a suite preapproval while every tool was rejected by the
    kernel. Both gates now share this single session-rule requirement.
    """
    import fnmatch as _fnmatch

    context = session_context or {}
    host = str(hostname or "").lower().rstrip(".")
    if not host:
        return False
    for rule in context.get("scope_rules") or []:
        if not isinstance(rule, dict):
            continue
        pattern = str(rule.get("pattern") or "").strip().lower()
        if (
            rule.get("rule_type") == "allow"
            and bool(rule.get("allow_private", False))
            and pattern
            and _fnmatch.fnmatch(host, pattern)
        ):
            return True
    return False


def allowed_origins(config: Optional[Mapping[str, Any]] = None) -> set[str]:
    settings = _settings(config)
    return {
        origin
        for origin in (normalize_origin(item) for item in settings.get("allowed_origins", []))
        if origin
    }


def is_local_lab_scope(
    *,
    target: str,
    session_context: Mapping[str, Any] | None,
) -> tuple[bool, str, str]:
    """Shared "local lab scope" definition (no approval power).

    Returns ``(in_scope, reason, origin)``. A target is in local lab scope
    when it is a local fixture hostname AND the session carries an explicit
    ``allow`` rule with ``allow_private: true`` matching the hostname.

    This intentionally does NOT require yaml allowlist membership: the recon
    mission uses it to apply tighter bounds and skip external perimeter
    tools, which is a conservative behavior that is safe for any explicitly
    scoped local target. Approval power (``is_authorized_lab_target``)
    adds the yaml allowlist on top.
    """
    origin = normalize_origin(target)
    context = session_context or {}
    try:
        hostname = (urlsplit(str(target)).hostname or "").lower().rstrip(".")
    except ValueError:
        hostname = ""
    if not origin:
        return False, "target origin is not a valid HTTP(S) lab URL", origin
    if not _is_local_lab_hostname(hostname):
        return False, "target is not a local lab hostname", origin
    if not _scope_allows_private_lab(context, hostname):
        return (
            False,
            (
                "session scope lacks an explicit allow rule with "
                f"allow_private:true matching '{hostname}'"
            ),
            origin,
        )
    return True, "explicitly scoped local lab target", origin


def is_authorized_lab_target(
    *,
    target: str,
    session_context: Mapping[str, Any] | None,
    config: Optional[Mapping[str, Any]] = None,
) -> tuple[bool, str, str]:
    """Single truth for "explicitly authorized local lab" (approval power).

    Returns ``(authorized, reason, origin)``. On top of
    ``is_local_lab_scope`` this requires the origin to be allowlisted in
    ``authorized_local_lab_mode``. The suite preapproval, the recon mission
    gate, and the safety kernel all derive from these two functions, so a
    preapproval can never claim authorization that the kernel or recon
    mission would deny: ``is_authorized_lab_target == True`` always implies
    ``is_local_lab_scope == True``.
    """
    in_scope, reason, origin = is_local_lab_scope(
        target=target,
        session_context=session_context,
    )
    if not in_scope:
        return False, reason, origin
    if origin not in allowed_origins(config):
        return False, "target origin is not an allowlisted local lab", origin
    return True, "explicitly authorized local lab suite", origin


def issue_preapproval(
    *,
    session_id: str,
    target: str,
    session_context: Mapping[str, Any] | None,
    scan_config: Mapping[str, Any] | None = None,
    config: Optional[Mapping[str, Any]] = None,
) -> LocalLabPreapproval:
    """Issue a per-job preapproval only after session authorization checks."""
    settings = _settings(config)
    origin = normalize_origin(target)
    context = session_context or {}
    requested = bool((scan_config or {}).get("authorized_local_lab_mode", True))

    if not bool(settings.get("enabled", False)):
        return LocalLabPreapproval(False, "authorized local lab mode disabled", origin)
    if not requested:
        return LocalLabPreapproval(False, "job did not request authorized local lab mode", origin)
    if not session_id or not bool(context.get("authorization_confirmed", False)):
        return LocalLabPreapproval(False, "explicit session authorization is required", origin)
    authorized, reason, _ = is_authorized_lab_target(
        target=target,
        session_context=context,
        config=config,
    )
    if not authorized:
        return LocalLabPreapproval(False, reason, origin)

    digest = stable_digest({
        "session_id": session_id,
        "target_origin": origin,
        "allowed_origins": sorted(allowed_origins(config)),
        "policy": dict(settings),
    }, 40)
    return LocalLabPreapproval(
        True,
        "explicitly authorized local lab suite",
        origin,
        f"labpre_{digest}",
        "session_authorization",
    )


def action_target(action: str, fallback_target: str = "") -> str:
    match = _URL_RE.search(str(action or ""))
    return match.group(0).rstrip(".,;:") if match else fallback_target


def allows_action(
    *,
    target: str,
    action: str,
    context_text: str,
    risk: str,
    preapproval: LocalLabPreapproval,
    config: Optional[Mapping[str, Any]] = None,
) -> bool:
    """Return whether an already-issued lab preapproval covers auto-run.

    The preapproval is deliberately not a mutation approval. Explicitly
    authorized private targets outside the local lab are handled by the
    session scope rule in ``SafetyKernel``; this helper only covers the
    bounded detector fast path.
    """
    if not preapproval.approved:
        return False
    settings = _settings(config)
    actual_origin = normalize_origin(action_target(action, target))
    if actual_origin != preapproval.target_origin:
        return False
    allowed_risks = {
        str(item).lower()
        for item in settings.get("allowed_risks", ["medium", "high"])
    }
    if str(risk).lower() not in allowed_risks:
        return False
    if _has_mutating_action_signal(action, context_text):
        return False
    return True


def preapproval_from_context(context: Any) -> LocalLabPreapproval:
    """Build the immutable approval value stored on ToolExecutionContext."""
    return LocalLabPreapproval(
        approved=bool(getattr(context, "authorized_lab_mode", False)),
        reason="context preapproval",
        target_origin=str(getattr(context, "authorized_lab_origin", "")),
        preapproval_id=str(getattr(context, "suite_preapproval_id", "")),
        source="session_authorization" if getattr(context, "authorized_lab_mode", False) else "none",
    )
