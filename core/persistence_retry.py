"""Small, idempotency-aware retry helpers for durable control-plane writes.

The helpers are intentionally limited to transient transport/control-plane
failures.  They never retry policy, foreign-key, validation-integrity, or
application errors.  Callers should use them only for reads or idempotent
upserts/updates whose stable keys make an ambiguous timeout safe to replay.
"""

from __future__ import annotations

import time
from typing import Callable, TypeVar


T = TypeVar("T")


_TRANSIENT_MARKERS = (
    "timeout",
    "temporarily unavailable",
    "connection reset",
    "connection refused",
    "server disconnected",
    "bad gateway",
    "gateway timeout",
    "service unavailable",
    "status code 502",
    "status code 503",
    "status code 504",
)


def is_transient_persistence_error(exc: BaseException) -> bool:
    """Return true only for failures that are safe to retry at the boundary."""

    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    name = type(exc).__name__.lower()
    text = str(exc or "").lower()
    return any(marker in name or marker in text for marker in _TRANSIENT_MARKERS)


def execute_with_persistence_retry(
    operation: Callable[[], T],
    *,
    attempts: int = 3,
    backoff_seconds: float = 0.25,
) -> T:
    """Execute a read/idempotent write and retry transient failures.

    A timeout can be raised after Supabase has committed a write.  Retrying
    the same stable-key upsert/update is therefore preferable to returning a
    false persistence failure.  Non-transient failures remain immediate and
    the final exception is preserved for fail-closed callers.
    """

    total_attempts = max(1, min(5, int(attempts)))
    delay = max(0.0, min(5.0, float(backoff_seconds)))
    for attempt in range(total_attempts):
        try:
            return operation()
        except Exception as exc:
            if not is_transient_persistence_error(exc) or attempt >= total_attempts - 1:
                raise
            if delay:
                time.sleep(delay * (attempt + 1))
    raise RuntimeError("persistence retry exhausted")


__all__ = ["execute_with_persistence_retry", "is_transient_persistence_error"]
