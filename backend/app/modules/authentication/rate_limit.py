"""
Lightweight in-memory sliding-window rate limiter for authentication endpoints.

Protects `/api/v1/auth/login` and `/api/v1/auth/register` against brute-force
and credential-stuffing bursts without adding external dependencies.
"""

from collections import defaultdict, deque
import time
from threading import Lock
from typing import Deque, Dict

from fastapi import Request, status

from app.core.exceptions import AppException

_LOCK = Lock()
_REQUEST_LOG: Dict[str, Deque[float]] = defaultdict(deque)


def clear_auth_rate_limits() -> None:
    """Clear all recorded rate-limit timestamps (used by automated tests)."""
    with _LOCK:
        _REQUEST_LOG.clear()


def _extract_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for", "").strip()
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _enforce_rate_limit(bucket: str, max_requests: int, window_seconds: int) -> None:
    now = time.monotonic()
    cutoff = now - window_seconds

    with _LOCK:
        timestamps = _REQUEST_LOG[bucket]
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= max_requests:
            raise AppException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                error_code="RATE_LIMIT_EXCEEDED",
                message="Too many authentication attempts. Please wait a moment and try again.",
            )

        timestamps.append(now)


def rate_limit_login(request: Request) -> None:
    """Allow up to 15 login requests per 60 seconds per client IP."""
    ip = _extract_client_ip(request)
    _enforce_rate_limit(f"login:{ip}", max_requests=15, window_seconds=60)


def rate_limit_register(request: Request) -> None:
    """Allow up to 10 registration requests per 60 seconds per client IP."""
    ip = _extract_client_ip(request)
    _enforce_rate_limit(f"register:{ip}", max_requests=10, window_seconds=60)
