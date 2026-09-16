"""
SSL/TLS SCANNER
===============
Comprehensive SSL/TLS testing using testssl.sh.

Usage:
    from tools.ssl_scanner import ssl_scanner
"""

from core.tool_transport import guarded_subprocess as subprocess
import json
import os
import tempfile
from typing import Any, Dict
from urllib.parse import urlsplit

from core.tool_decorator import langchain_tool as tool
from core.rate_limiter import rate_limiter
from core.cancellation import check_cancelled
from core.checkpoint import require_approval

try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except ImportError:
    pass


def _tls_target(url: str) -> Dict[str, Any]:
    """Classify a scanner target before asking testssl to connect.

    ``testssl.sh`` accepts a host (and optionally a port), not an arbitrary
    HTTP URL.  More importantly, sending a plain HTTP endpoint to a TLS tool
    is an applicability mismatch, not a failed vulnerability test.  Keep the
    distinction typed so the execution-integrity layer can account for it
    without opening a false failure circuit breaker.
    """
    raw = str(url or "").strip()
    if not raw:
        return {
            "state": "invalid",
            "reason": "tls_target_invalid_url",
            "scheme": "",
            "host": "",
            "port": None,
            "label": "",
        }

    try:
        parsed = urlsplit(raw)
    except ValueError:
        return {
            "state": "invalid",
            "reason": "tls_target_invalid_url",
            "scheme": "",
            "host": "",
            "port": None,
            "label": "",
        }

    scheme = parsed.scheme.lower()
    try:
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError:
        host = ""
        port = None

    if not scheme or not host or parsed.username or parsed.password:
        return {
            "state": "invalid",
            "reason": "tls_target_invalid_url",
            "scheme": scheme,
            "host": host,
            "port": port,
            "label": host,
        }

    label_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
    label = label_host if port is None else f"{label_host}:{port}"

    if scheme == "https":
        return {
            "state": "applicable",
            "reason": "",
            "scheme": scheme,
            "host": host,
            "port": port,
            "label": label,
        }
    if scheme == "http":
        return {
            "state": "not_applicable",
            "reason": "tls_not_applicable_http",
            "scheme": scheme,
            "host": host,
            "port": port,
            "label": label,
        }
    return {
        "state": "not_applicable",
        "reason": "tls_scheme_unsupported",
        "scheme": scheme,
        "host": host,
        "port": port,
        "label": label,
    }


def _domain_of(url: str) -> str:
    """Return the host accepted by legacy callers of this module."""
    return str(_tls_target(url).get("host") or "")


def _testssl_target(target: Dict[str, Any]) -> str:
    """Build a host[:port] value without passing URL paths to testssl."""
    return str(target.get("label") or target.get("host") or "")


def _status_payload(
    status: str,
    *,
    target: Dict[str, Any],
    reason: str,
    error: str = "",
    retryable: bool = False,
) -> str:
    payload: Dict[str, Any] = {
        "status": status,
        "protocol": target.get("scheme") or "",
        "target": target.get("label") or "",
        "reason": reason,
    }
    if status == "SKIPPED":
        payload.update({
            "skip_reason": reason,
            "skip_class": "not_applicable",
            "coverage_required": False,
        })
    if error:
        payload["error"] = error
    if retryable:
        payload["retryable"] = True
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _logger():
    from tools.custom_tools import exec_logger
    return exec_logger


@tool("ssl_scanner")
def ssl_scanner(url: str) -> str:
    """
    Comprehensive SSL/TLS testing using testssl.sh.
    Checks for vulnerabilities, misconfigurations, and certificate issues.
    
    Args:
        url: Target URL (e.g., https://example.com)
    """
    tool_name = "SSL/TLS Scanner"
    logger = _logger()
    logger.add_log(tool_name, "START", f"Starting SSL/TLS scan on {url}")
    if check_cancelled(logger): return "CANCELLED: job cancelled by user."

    target = _tls_target(url)
    if target["state"] == "not_applicable":
        reason = str(target["reason"])
        logger.add_log(
            tool_name,
            "SKIPPED",
            f"TLS scan not applicable for {target.get('label') or url}: {reason}",
        )
        return _status_payload("SKIPPED", target=target, reason=reason)
    if target["state"] == "invalid":
        reason = str(target["reason"])
        logger.add_log(tool_name, "ERROR", f"Invalid TLS target: {reason}")
        return _status_payload(
            "FAILED",
            target=target,
            reason=reason,
            error=reason,
        )

    approved = require_approval(
        action=f"SSL/TLS scan on {url}",
        context="Running testssl.sh for comprehensive SSL/TLS analysis",
        risk="low",
        exec_logger=logger,
    )
    if not approved:
        return "CANCELLED: approval rejected or timeout."

    domain = _testssl_target(target)
    output_file = ""

    try:
        # Create temp output file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            output_file = f.name

        # Run testssl
        cmd = [
            "testssl",
            "--jsonfile", output_file,
            "--quiet",
            "--fast",
            "--ip", "one",
            "--color", "0",
            domain,
        ]

        # Apply stealth mode
        if os.environ.get("STEALTH_MODE", "0") == "1":
            cmd.append("--slow")

        logger.add_log(tool_name, "PROCESSING", f"Running testssl on {domain}")

        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=600,  # 10 minute timeout
        )

        # Parse testssl JSON output.  A non-zero process with no structured
        # output is an actual scanner/transport failure; it must not become a
        # misleading "no issues found" observation.
        findings = []
        if os.path.exists(output_file):
            try:
                with open(output_file, 'r') as f:
                    for line in f:
                        try:
                            data = json.loads(line.strip())
                            findings.append(data)
                        except json.JSONDecodeError:
                            continue
            except Exception as e:
                logger.add_log(tool_name, "WARNING", f"Failed to parse testssl output: {e}")
            finally:
                try:
                    os.unlink(output_file)
                except OSError:
                    pass

        if result.returncode != 0:
            stderr = str(result.stderr or "").strip().replace("\n", " ")[:1000]
            reason = "tls_scan_command_failed"
            logger.add_log(
                tool_name,
                "ERROR",
                f"testssl exited with {result.returncode}: {stderr or 'no stderr'}",
            )
            return _status_payload(
                "PARTIAL" if findings else "FAILED",
                target=target,
                reason=reason,
                error=stderr or f"testssl exit code {result.returncode}",
                retryable=True,
            )

        # Categorize findings
        vulnerabilities = []
        warnings = []
        info = []

        for finding in findings:
            severity = finding.get("severity", "INFO")
            id_name = finding.get("id", "")
            finding_type = finding.get("finding", "")

            if severity in ["CRITICAL", "HIGH"]:
                vulnerabilities.append({
                    "type": id_name,
                    "severity": severity,
                    "detail": finding_type,
                    "cve": finding.get("cve", ""),
                })
            elif severity == "MEDIUM":
                warnings.append({
                    "type": id_name,
                    "severity": severity,
                    "detail": finding_type,
                })
            else:
                info.append({
                    "type": id_name,
                    "severity": severity,
                    "detail": finding_type,
                })

        # Build report
        output = f"=== SSL/TLS SCAN RESULTS FOR {domain} ===\n"
        output += f"Tool: testssl.sh\n\n"

        if vulnerabilities:
            output += f"🔴 VULNERABILITIES ({len(vulnerabilities)})\n"
            for v in vulnerabilities:
                output += f"  ▸ [{v['severity']}] {v['type']}\n"
                if v['detail']:
                    output += f"    {v['detail'][:200]}\n"
                if v.get('cve'):
                    output += f"    CVE: {v['cve']}\n"
            output += "\n"

        if warnings:
            output += f"🟡 WARNINGS ({len(warnings)})\n"
            for w in warnings:
                output += f"  ▸ [{w['severity']}] {w['type']}\n"
                if w['detail']:
                    output += f"    {w['detail'][:200]}\n"
            output += "\n"

        if info:
            output += f"ℹ️ INFO ({len(info)})\n"
            for i in info[:10]:  # Limit info items
                output += f"  ▸ {i['type']}: {i['detail'][:150]}\n"
            output += "\n"

        if not findings:
            output += "[✅] No SSL/TLS issues found.\n"

        # Summary
        output += f"\nSummary: {len(vulnerabilities)} critical/high, {len(warnings)} medium, {len(info)} info\n"

        logger.add_log(tool_name, "SUCCESS",
            f"SSL/TLS scan complete. Found: {len(vulnerabilities)} vulns, {len(warnings)} warnings")

        return output

    except subprocess.TimeoutExpired:
        if os.path.exists(output_file):
            try:
                os.unlink(output_file)
            except OSError:
                pass
        return _status_payload(
            "PARTIAL",
            target=target,
            reason="tls_scan_timeout",
            error="SSL/TLS scan timed out after 10 minutes.",
            retryable=True,
        )
    except FileNotFoundError:
        if os.path.exists(output_file):
            try:
                os.unlink(output_file)
            except OSError:
                pass
        return _status_payload(
            "FAILED",
            target=target,
            reason="tls_scanner_dependency_missing",
            error="testssl command not found.",
        )
    except Exception as e:
        if os.path.exists(output_file):
            try:
                os.unlink(output_file)
            except OSError:
                pass
        return _status_payload(
            "FAILED",
            target=target,
            reason="tls_scan_transport_or_execution_error",
            error=str(e)[:1000],
            retryable=True,
        )
