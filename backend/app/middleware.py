"""Security headers + lightweight rate limiting (Phase 12).

Both are wired in :func:`app.main.create_app`. Rate limiting is a fixed-window
counter behind a small backend interface: an in-memory store by default (no
Redis required — tests stay offline) and an optional Redis backend
(``RATE_LIMIT_BACKEND=redis``) that shares counters across workers. If Redis is
selected but unavailable, the limiter logs once and falls back to in-memory.
Limits/enablement are read from ``settings`` at request time so tests can toggle
them.
"""

from __future__ import annotations

import re
import threading
import time

from fastapi import Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.logging_config import get_logger

logger = get_logger("evalforge.middleware")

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
# Rate limiting — pluggable fixed-window backends
# --------------------------------------------------------------------------- #
_TEST_PATH = re.compile(r".*/providers/[^/]+/test/?$")


class InMemoryRateLimiter:
    """Per-process fixed-window counter. The default; needs no dependencies."""

    def __init__(self) -> None:
        # key -> (window_start_epoch, count)
        self._store: dict[str, tuple[float, int]] = {}
        self._lock = threading.Lock()

    def hit(
        self, key: str, limit: int, window_seconds: int, now: float
    ) -> tuple[bool, int]:
        with self._lock:
            start, count = self._store.get(key, (now, 0))
            if now - start >= window_seconds:
                start, count = now, 0
            count += 1
            self._store[key] = (start, count)
        if count > limit:
            retry_after = int(window_seconds - (now - start)) + 1
            return False, max(retry_after, 1)
        return True, 0

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


class RedisRateLimiter:
    """Fixed-window counter shared across workers via Redis INCR/EXPIRE.

    Counters live under ``ratelimit:`` keys that expire after their window, so
    no cleanup is needed. Any Redis error propagates so the caller can fall back
    to the in-memory limiter for that request.
    """

    def __init__(self, client) -> None:  # noqa: ANN001 - redis client (optional dep)
        self._client = client

    def hit(
        self, key: str, limit: int, window_seconds: int, now: float
    ) -> tuple[bool, int]:
        redis_key = f"ratelimit:{key}"
        count = self._client.incr(redis_key)
        if count == 1:
            self._client.expire(redis_key, window_seconds)
        if count > limit:
            ttl = self._client.ttl(redis_key)
            retry_after = ttl if isinstance(ttl, int) and ttl > 0 else window_seconds
            return False, max(retry_after, 1)
        return True, 0

    def clear(self) -> None:
        # Scoped delete keeps a shared Redis tidy without a FLUSHDB.
        for redis_key in self._client.scan_iter("ratelimit:*"):
            self._client.delete(redis_key)


# Lazily built singleton so the backend choice (and any Redis connection) is
# resolved once, on first use, and reused across requests.
_LIMITER: InMemoryRateLimiter | RedisRateLimiter | None = None
_MEMORY_FALLBACK = InMemoryRateLimiter()


def _build_redis_limiter() -> RedisRateLimiter | None:
    """Return a Redis-backed limiter, or ``None`` to trigger memory fallback."""
    try:
        import redis  # optional dependency

        client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
        client.ping()  # fail fast if the server is unreachable
        logger.info("Rate limiter using Redis backend")
        return RedisRateLimiter(client)
    except Exception as exc:  # noqa: BLE001 - any failure → safe in-memory fallback
        logger.warning(
            "RATE_LIMIT_BACKEND=redis but Redis is unavailable (%s); "
            "falling back to in-memory rate limiting.",
            type(exc).__name__,
        )
        return None


def _get_limiter() -> InMemoryRateLimiter | RedisRateLimiter:
    global _LIMITER
    if _LIMITER is None:
        if settings.RATE_LIMIT_BACKEND.lower() == "redis":
            _LIMITER = _build_redis_limiter() or _MEMORY_FALLBACK
        else:
            _LIMITER = _MEMORY_FALLBACK
    return _LIMITER


def reset_rate_limit() -> None:
    """Clear all rate-limit counters and reset backend selection (used by tests)."""
    global _LIMITER
    _MEMORY_FALLBACK.clear()
    if _LIMITER is not None and _LIMITER is not _MEMORY_FALLBACK:
        try:
            _LIMITER.clear()
        except Exception:  # noqa: BLE001 - best effort; never break tests on Redis
            pass
    _LIMITER = None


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
        f"{p}/analytics/compare/pairwise-eval-runs",
    }


def is_expensive(method: str, path: str) -> bool:
    if method.upper() != "POST":
        return False
    p = path.rstrip("/")
    if p in _expensive_paths():
        return True
    return bool(_TEST_PATH.match(p))


def _hit(key: str, limit: int, window_seconds: int, now: float) -> tuple[bool, int]:
    limiter = _get_limiter()
    try:
        return limiter.hit(key, limit, window_seconds, now)
    except Exception as exc:  # noqa: BLE001 - Redis hiccup: degrade to in-memory
        logger.warning(
            "Rate-limit backend error (%s); using in-memory for this request.",
            type(exc).__name__,
        )
        return _MEMORY_FALLBACK.hit(key, limit, window_seconds, now)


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
