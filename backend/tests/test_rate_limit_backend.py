"""Unit tests for the pluggable rate-limit backends (Phase 12 hardening)."""

from __future__ import annotations

import pytest

from app import middleware
from app.config import settings
from app.middleware import InMemoryRateLimiter, RedisRateLimiter


def test_in_memory_limiter_enforces_limit_and_window() -> None:
    limiter = InMemoryRateLimiter()
    now = 1000.0
    # Three hits allowed, fourth blocked within the same window.
    assert limiter.hit("k", 3, 60, now)[0] is True
    assert limiter.hit("k", 3, 60, now)[0] is True
    assert limiter.hit("k", 3, 60, now)[0] is True
    allowed, retry = limiter.hit("k", 3, 60, now)
    assert allowed is False
    assert retry >= 1
    # After the window elapses the counter resets.
    assert limiter.hit("k", 3, 60, now + 61)[0] is True


class _FakeRedis:
    """Minimal fake implementing the INCR/EXPIRE/TTL surface the limiter uses."""

    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.ttls: dict[str, int] = {}

    def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    def expire(self, key: str, seconds: int) -> None:
        self.ttls[key] = seconds

    def ttl(self, key: str) -> int:
        return self.ttls.get(key, -1)


def test_redis_limiter_enforces_limit() -> None:
    limiter = RedisRateLimiter(_FakeRedis())
    now = 1000.0
    assert limiter.hit("k", 2, 60, now)[0] is True
    assert limiter.hit("k", 2, 60, now)[0] is True
    allowed, retry = limiter.hit("k", 2, 60, now)
    assert allowed is False
    assert retry == 60  # falls back to the window when TTL is available


def test_redis_backend_falls_back_to_memory_when_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "RATE_LIMIT_BACKEND", "redis")
    # Unreachable port (or missing redis package) → both raise → safe fallback.
    monkeypatch.setattr(settings, "REDIS_URL", "redis://127.0.0.1:6390/0")
    middleware.reset_rate_limit()
    try:
        limiter = middleware._get_limiter()
        assert isinstance(limiter, InMemoryRateLimiter)
    finally:
        middleware.reset_rate_limit()


def test_default_backend_is_in_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "RATE_LIMIT_BACKEND", "memory")
    middleware.reset_rate_limit()
    try:
        assert isinstance(middleware._get_limiter(), InMemoryRateLimiter)
    finally:
        middleware.reset_rate_limit()
