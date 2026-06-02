"""Security headers + lightweight rate limiting (Phase 12).

Both are wired in :func:`app.main.create_app`. Rate limiting uses an in-memory
fixed-window store by default (no Redis required — tests stay offline); a Redis
backend can be layered later behind the same interface. Limits/enablement are
read from ``settings`` at request time so tests can toggle them.
"""

from __future__ import annotations

import re
import time

from fastapi import Request
from fastapi.responses import JSONResponse

from app.config import settings

# --------------------------------------------------------------------------- #
# Security headers
# --------------------------------------------------------------------------- #
# CSP that permits our standalone reports' inline <style> but no scripts.
_API_CSP = (
    "default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
    "base-uri 'none'; frame-ancestors 'none'"
)


def apply_security_headers(response, path: str) -> None:
    """Attach hardening headers to API responses (idempotent)."""
    if not path.startswith("/api"):
        return
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cache-Control", "no-store")
    if path.startswith(settings.API_V1_PREFIX):
        response.headers.setdefault("Content-Security-Policy", _API_CSP)


# --------------------------------------------------------------------------- #
# Rate limiting
# --------------------------------------------------------------------------- #
# key -> (window_start_epoch, count)
_STORE: dict[str, tuple[float, int]] = {}

_TEST_PATH = re.compile(r".*/providers/[^/]+/test/?$")


def reset_rate_limit() -> None:
    """Clear all rate-limit counters (used by tests)."""
    _STORE.clear()


def _client_key(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "anonymous"


def _expensive_paths() -> set[str]:
    p = settings.API_V1_PREFIX.rstrip("/")
    return {
        f"{p}/eval-runs",
        f"{p}/redteam/runs",
        f"{p}/synthetic/generations",
        f"{p}/reports",
    }


def is_expensive(method: str, path: str) -> bool:
    if method.upper() != "POST":
        return False
    p = path.rstrip("/")
    if p in _expensive_paths():
        return True
    return bool(_TEST_PATH.match(p))


def _hit(key: str, limit: int, window_seconds: int, now: float) -> tuple[bool, int]:
    start, count = _STORE.get(key, (now, 0))
    if now - start >= window_seconds:
        start, count = now, 0
    count += 1
    _STORE[key] = (start, count)
    if count > limit:
        retry_after = int(window_seconds - (now - start)) + 1
        return False, max(retry_after, 1)
    return True, 0


def _limited_response(retry_after: int) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "rate_limited",
                "message": "Rate limit exceeded. Please slow down and retry.",
                "details": {"retry_after_seconds": retry_after},
            }
        },
        headers={"Retry-After": str(retry_after)},
    )


def check_rate_limit(request: Request) -> JSONResponse | None:
    """Return a 429 response if the request exceeds a limit, else ``None``."""
    if not settings.RATE_LIMIT_ENABLED:
        return None
    path = request.url.path
    if not path.startswith(settings.API_V1_PREFIX):
        return None

    now = time.time()
    client = _client_key(request)

    # Per-minute default budget for every API request.
    allowed, retry = _hit(
        f"{client}:default",
        settings.RATE_LIMIT_DEFAULT_PER_MINUTE,
        60,
        now,
    )
    if not allowed:
        return _limited_response(retry)

    # Stricter per-hour budget for expensive write endpoints.
    if is_expensive(request.method, path):
        allowed, retry = _hit(
            f"{client}:expensive",
            settings.RATE_LIMIT_EXPENSIVE_PER_HOUR,
            3600,
            now,
        )
        if not allowed:
            return _limited_response(retry)
    return None
