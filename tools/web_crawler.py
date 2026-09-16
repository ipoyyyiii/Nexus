"""
WEB CRAWLER
===========
Endpoint discovery using katana web crawler.

Usage:
    from tools.web_crawler import web_crawler
"""

from core.tool_transport import guarded_subprocess as subprocess
import tempfile
import os
import json
from urllib.parse import urlsplit
from core.tool_decorator import langchain_tool as tool
from core.rate_limiter import rate_limiter
from core.cancellation import check_cancelled
from core.checkpoint import require_approval
from core.coverage_work_queue import normalize_work_target
from core.structured_contract import ObservationV1, ToolErrorV1, ToolResultV1

try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except ImportError:
    pass


def _domain_of(url: str) -> str:
    try:
        from urllib.parse import urlparse
        return urlparse(url).netloc.split(":")[0].lower()
    except Exception:
        return url


def _logger():
    from tools.custom_tools import exec_logger
    return exec_logger


def _binary_session_metrics(url: str) -> dict:
    """Record that katana is deliberately running without auth state.

    Katana's CLI does not accept the Nexus session vault.  Silent auth
    guessing is worse than an explicit anonymous ledger because it makes
    authenticated coverage look complete when it was never exercised.
    """
    try:
        from core.identity_context import get_execution_context
        from core.session_rules import SessionDirectiveV1, attach_session_to_kwargs

        context = get_execution_context()
        raw = {
            "session_id": getattr(context, "session_id", "") if context else "",
            "identity_id": getattr(context, "identity_id", "") if context else "",
            "auth_context_id": getattr(context, "auth_context_id", "") if context else "",
        }
        _, requested = attach_session_to_kwargs(_domain_of(url), raw)
        directive = SessionDirectiveV1(
            domain=requested.domain,
            session_id=requested.session_id,
            identity_id=requested.identity_id,
            auth_context_id=requested.auth_context_id,
            action="anonymous",
            cookie_names=requested.cookie_names,
            header_names=requested.header_names,
            storage_state_present=False,
            reason="binary_scanner_cannot_inject_session",
        )
        requested_action = requested.action
    except Exception:
        directive = {
            "schema_version": "1.0",
            "domain": _domain_of(url),
            "action": "anonymous",
            "reason": "binary_scanner_cannot_inject_session",
            "cookie_names": [],
            "header_names": [],
            "storage_state_present": False,
        }
        requested_action = "anonymous"
    projection = directive.to_dict() if hasattr(directive, "to_dict") else directive
    return {
        "session": projection,
        "session_action": "anonymous",
        "interaction_log": [{
            "type": "session_attach",
            "action": "anonymous",
            "requested_action": requested_action,
            "reason": "binary_scanner_cannot_inject_session",
            "domain": _domain_of(url),
        }],
    }


def _in_scope_endpoint(value: str, base_url: str, scope: str) -> str:
    """Return a canonical, value-free endpoint only when it is in scope."""
    try:
        parsed = urlsplit(value.strip())
        base = urlsplit(base_url.strip())
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return ""
        if parsed.username or parsed.password or parsed.fragment:
            return ""
        host = parsed.hostname.lower().rstrip(".")
        base_host = (base.hostname or "").lower().rstrip(".")
        if scope == "host" and host != base_host:
            return ""
        if scope in {"subdomain", "domain"} and host != base_host and not host.endswith(f".{base_host}"):
            return ""
        if base.port != parsed.port:
            return ""
        return normalize_work_target(value, base_url)
    except (TypeError, ValueError):
        return ""


def _typed_web_result(
    url: str,
    status: str,
    summary: str,
    metrics: dict,
    *,
    observations: list[ObservationV1] | None = None,
    errors: list[ToolErrorV1] | None = None,
    depth: int = 2,
    scope: str = "subdomain",
) -> ToolResultV1:
    return ToolResultV1(
        tool_name="web_crawler",
        category="recon",
        target=url,
        status=status,
        inputs_redacted={"url": url, "depth": depth, "scope": scope},
        summary=summary,
        observations=observations or [],
        metrics=metrics,
        errors=errors or [],
    )


@tool("web_crawler")
def web_crawler(url: str, depth: int = 2, scope: str = "subdomain") -> str:
    """
    Discover endpoints using katana web crawler.
    
    Args:
        url: Target URL to crawl
        depth: Crawl depth (1-5, default 2)
        scope: Crawl scope (subdomain, domain, host)
    """
    tool_name = "Web Crawler"
    logger = _logger()
    if logger:
        logger.add_log(tool_name, "START", f"Starting web crawl on {url}")
    session_metrics = _binary_session_metrics(url)
    try:
        depth = max(1, min(5, int(depth)))
    except (TypeError, ValueError):
        depth = 2
    if scope not in {"subdomain", "domain", "host"}:
        return _typed_web_result(
            url, "failed", "Web crawl rejected: invalid scope.", session_metrics,
            errors=[ToolErrorV1(code="invalid_scope", message="scope must be subdomain, domain, or host")],
            depth=depth, scope=str(scope),
        )
    try:
        parsed_url = urlsplit(str(url).strip())
        valid_url = (
            parsed_url.scheme.lower() in {"http", "https"}
            and bool(parsed_url.hostname)
            and not parsed_url.username
            and not parsed_url.password
        )
    except ValueError:
        valid_url = False
    if not valid_url:
        return _typed_web_result(
            url, "failed", "Web crawl rejected: invalid target URL.", session_metrics,
            errors=[ToolErrorV1(code="invalid_target", message="target must be an HTTP(S) URL without credentials")],
            depth=depth, scope=scope,
        )
    if check_cancelled(logger):
        return _typed_web_result(
            url, "cancelled", "Web crawl cancelled before dispatch.", session_metrics,
            errors=[ToolErrorV1(code="cancelled", message="job cancelled by user")],
            depth=depth, scope=scope,
        )

    approved = require_approval(
        action=f"Web crawl on {url}",
        context=f"Discovering endpoints with depth={depth}, scope={scope}",
        risk="read_only",
        exec_logger=logger,
    )
    if not approved:
        return _typed_web_result(
            url, "cancelled", "Web crawl cancelled: approval rejected or timed out.", session_metrics,
            errors=[ToolErrorV1(code="approval_rejected", message="approval rejected or timed out")],
            depth=depth, scope=scope,
        )

    domain = _domain_of(url)

    output_file = ""
    try:
        # Create temp output file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            output_file = f.name

        # Run katana
        cmd = [
            "katana",
            "-u", url,
            "-d", str(depth),
            "-o", output_file,
            "-silent",
            "-jc",  # JavaScript crawling
            "-ef", "css,png,jpg,jpeg,gif,svg,ico,woff,woff2,ttf,eot",  # Exclude static files
            "-timeout", "10",
        ]

        # Apply scope
        if scope == "subdomain":
            cmd.extend(["-fs", "subdomain"])
        elif scope == "domain":
            cmd.extend(["-fs", "domain"])
        elif scope == "host":
            cmd.extend(["-fs", "host"])

        # Apply stealth mode
        if os.environ.get("STEALTH_MODE", "0") == "1":
            cmd.extend(["-delay", "1", "-concurrency", "5"])

        logger.add_log(tool_name, "PROCESSING", f"Crawling {url} with depth={depth}")

        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=300,  # 5 minute timeout
        )

        # Parse katana output
        endpoints = []
        if os.path.exists(output_file):
            with open(output_file, 'r') as f:
                for line in f:
                    endpoint = line.strip()
                    if endpoint and endpoint.startswith("http"):
                        normalized = _in_scope_endpoint(endpoint, url, scope)
                        if normalized and normalized not in endpoints:
                            endpoints.append(normalized)
            os.unlink(output_file)

        observations = [
            ObservationV1(
                role="external",
                kind="endpoint_discovery",
                summary="Endpoint discovered by katana.",
                target_url=endpoint,
                method="GET",
                metadata={"source": "katana", "scope": scope, "session_action": "anonymous"},
            )
            for endpoint in endpoints
        ]

        # Categorize endpoints
        categories = {
            "api": [],
            "auth": [],
            "admin": [],
            "static": [],
            "dynamic": [],
            "other": [],
        }

        for endpoint in endpoints:
            endpoint_lower = endpoint.lower()
            if any(kw in endpoint_lower for kw in ["/api/", "/v1/", "/v2/", "/graphql"]):
                categories["api"].append(endpoint)
            elif any(kw in endpoint_lower for kw in ["/login", "/auth", "/signin", "/register"]):
                categories["auth"].append(endpoint)
            elif any(kw in endpoint_lower for kw in ["/admin", "/panel", "/dashboard"]):
                categories["admin"].append(endpoint)
            elif any(ext in endpoint_lower for ext in [".js", ".css", ".png", ".jpg", ".gif", ".svg"]):
                categories["static"].append(endpoint)
            elif "?" in endpoint or "=" in endpoint:
                categories["dynamic"].append(endpoint)
            else:
                categories["other"].append(endpoint)

        # Build report
        output = f"=== WEB CRAWL RESULTS FOR {url} ===\n"
        output += f"Tool: katana | Depth: {depth} | Scope: {scope}\n"
        output += f"Total endpoints: {len(endpoints)}\n\n"

        for cat_name, cat_endpoints in categories.items():
            if cat_endpoints:
                emoji = {"api": "🔌", "auth": "🔐", "admin": "🔴", "static": "📁", "dynamic": "⚡", "other": "📄"}.get(cat_name, "📄")
                output += f"{emoji} {cat_name.upper()} ({len(cat_endpoints)})\n"
                for ep in cat_endpoints[:15]:  # Limit per category
                    output += f"  - {ep}\n"
                output += "\n"

        if not endpoints:
            output += "[✅] No endpoints discovered.\n"

        if logger:
            logger.add_log(tool_name, "SUCCESS", f"Web crawl complete. Found: {len(endpoints)} endpoints")
        session_metrics.update({
            "endpoints_discovered": len(endpoints),
            "scope_filtered": True,
            "command_returncode": getattr(result, "returncode", 0),
        })
        status = "succeeded" if getattr(result, "returncode", 0) == 0 else "partial"
        errors = []
        if status == "partial":
            errors.append(ToolErrorV1(
                code="crawler_process_failed",
                message="katana exited with a non-zero status; discovered output is partial.",
                retryable=True,
                details={"returncode": getattr(result, "returncode", None)},
            ))
        return _typed_web_result(
            url, status, output, session_metrics,
            observations=observations, errors=errors, depth=depth, scope=scope,
        )

    except subprocess.TimeoutExpired:
        if os.path.exists(output_file):
            os.unlink(output_file)
        session_metrics.update({"timed_out": True, "endpoints_discovered": 0})
        return _typed_web_result(
            url, "partial", f"Web crawl timed out after 5 minutes for {domain}", session_metrics,
            errors=[ToolErrorV1(code="crawler_timeout", message=f"katana timed out for {domain}", retryable=True)],
            depth=depth, scope=scope,
        )
    except FileNotFoundError:
        return _typed_web_result(
            url, "failed", "katana executable was not found.", session_metrics,
            errors=[ToolErrorV1(code="crawler_binary_missing", message="katana executable was not found")],
            depth=depth, scope=scope,
        )
    except Exception as e:
        if os.path.exists(output_file):
            os.unlink(output_file)
        return _typed_web_result(
            url, "failed", "Web crawl failed.", session_metrics,
            errors=[ToolErrorV1(code="crawler_failed", message=str(e), retryable=True)],
            depth=depth, scope=scope,
        )
