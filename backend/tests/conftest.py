"""Shared pytest fixtures.

These tests exercise the API surface without requiring a live database — only
the health/version endpoints are covered in Phase 1, and they do not touch
Postgres (the readiness check degrades gracefully when the DB is absent).
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client bound directly to the ASGI app (no network)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
