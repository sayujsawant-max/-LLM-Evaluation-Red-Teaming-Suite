"""Tests for the health, readiness, and version endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

API = "/api/v1"


@pytest.mark.asyncio
async def test_health(client: AsyncClient) -> None:
    resp = await client.get(f"{API}/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {
        "status": "ok",
        "service": "evalforge-api",
        "version": "0.1.0",
    }


@pytest.mark.asyncio
async def test_version(client: AsyncClient) -> None:
    resp = await client.get(f"{API}/version")
    assert resp.status_code == 200
    body = resp.json()
    assert body["service"] == "evalforge-api"
    assert body["version"] == "0.1.0"
    assert body["status"] == "ok"


@pytest.mark.asyncio
async def test_ready_returns_checks(client: AsyncClient) -> None:
    """Readiness always responds 200 with a per-dependency check map.

    The DB may be absent in CI, so we assert on shape, not on db=True.
    """
    resp = await client.get(f"{API}/health/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert "database" in body["checks"]
    assert body["checks"]["redis"] is True


@pytest.mark.asyncio
async def test_root(client: AsyncClient) -> None:
    resp = await client.get("/")
    assert resp.status_code == 200
    assert resp.json()["service"] == "evalforge-api"


@pytest.mark.asyncio
async def test_placeholder_router(client: AsyncClient) -> None:
    """Routers not yet implemented still return the standard placeholder envelope.

    (Providers/datasets/eval-suites/eval-runs are real now; reports remains a stub.)
    """
    resp = await client.get(f"{API}/reports")
    assert resp.status_code == 200
    body = resp.json()
    assert body["items"] == []
    assert body["total"] == 0
    assert "message" in body
