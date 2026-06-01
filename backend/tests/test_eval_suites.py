"""Tests for the eval suite CRUD endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

API = "/api/v1/eval-suites"


def _payload(**over) -> dict:
    payload = {
        "name": "Core Relevance Suite",
        "metrics": ["latency", "cost", "answer_relevance"],
        "metric_config": {
            "latency_ms_max": 10000,
            "cost_usd_max": 0.10,
            "answer_relevance_min": 0.25,
        },
    }
    payload.update(over)
    return payload


@pytest.mark.asyncio
async def test_create_and_list_suite(client: AsyncClient) -> None:
    resp = await client.post(API, json=_payload())
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["metrics"] == ["latency", "cost", "answer_relevance"]
    assert body["metric_config"]["answer_relevance_min"] == 0.25

    listing = await client.get(API)
    assert listing.json()["total"] == 1


@pytest.mark.asyncio
async def test_update_suite(client: AsyncClient) -> None:
    created = (await client.post(API, json=_payload())).json()
    resp = await client.put(
        f"{API}/{created['id']}",
        json={"name": "Renamed", "metric_config": {"answer_relevance_min": 0.4}},
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Renamed"
    assert resp.json()["metric_config"]["answer_relevance_min"] == 0.4


@pytest.mark.asyncio
async def test_delete_suite(client: AsyncClient) -> None:
    created = (await client.post(API, json=_payload())).json()
    resp = await client.delete(f"{API}/{created['id']}")
    assert resp.status_code == 204
    assert (await client.get(API)).json()["total"] == 0


@pytest.mark.asyncio
async def test_get_missing_suite_404(client: AsyncClient) -> None:
    resp = await client.get(f"{API}/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404
