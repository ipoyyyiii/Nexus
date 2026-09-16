"""Mitmproxy addon for typed, observation-only passive response analysis.

The addon deliberately does not create candidates or validated findings. It
delegates all checks to ``core.passive_rules`` so browser, MITM, and direct
HTTP observations share one rule vocabulary and redaction boundary.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mitmproxy import http

from core.passive_rules import run_passive_rules
from core.redact import redact


FINDINGS: list[dict[str, Any]] = []
_OUTPUT_PATH = Path("/tmp/mitm_findings.json")


def _headers(response: http.Response) -> dict[str, Any]:
    """Copy response headers while preserving repeated Set-Cookie values."""

    pairs: list[tuple[Any, Any]] = []
    try:
        pairs = list(response.headers.items(multi=True))
    except (AttributeError, TypeError):
        try:
            pairs = list(response.headers.items())
        except Exception:
            pairs = []

    normalized: dict[str, Any] = {}
    for key, value in pairs:
        name = str(key).lower().strip()
        if not name:
            continue
        text = str(value)[:8000]
        previous = normalized.get(name)
        if previous is None:
            normalized[name] = text
        elif isinstance(previous, list):
            previous.append(text)
        else:
            normalized[name] = [previous, text]
    return normalized


def response(flow: http.HTTPFlow) -> None:
    """Record typed passive observations for one completed HTTP response."""

    request, response_obj = flow.request, flow.response
    if response_obj is None:
        return

    url = str(request.pretty_url or "")[:8000]
    flow_id = str(getattr(flow, "id", "") or "unknown")[:200]
    source_id = f"mitm:{flow_id}"
    observation_id = f"obs:{flow_id}"
    headers = _headers(response_obj)
    metadata = {
        "response_status": int(response_obj.status_code),
        "set_cookie": headers.get("set-cookie", []),
        "source": "mitmproxy",
    }

    for finding in run_passive_rules(
        url,
        headers,
        metadata,
        observation_id=observation_id,
        source_id=source_id,
    ):
        row = finding.to_dict()
        row.update({
            "method": str(request.method or "GET")[:20],
            "status_code": int(response_obj.status_code),
            # Preserve the old label list for consumers that only display
            # issue names; the typed fields remain the source of truth.
            "issues": [finding.rule_id],
            "source": "mitmproxy",
        })
        FINDINGS.append(redact(row))
        if len(FINDINGS) > 100:
            del FINDINGS[:-100]


def done() -> None:
    """Persist at most 100 redacted observation rows for later ingestion."""

    _OUTPUT_PATH.write_text(
        json.dumps(FINDINGS[-100:], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
