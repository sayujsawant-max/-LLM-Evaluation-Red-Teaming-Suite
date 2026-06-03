"""Tests for the eval run endpoints (Celery enqueue is mocked)."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EvalResult
from app.routers import eval_runs as eval_runs_router

SUITES = "/api/v1/eval-suites"
PROVIDERS = "/api/v1/providers"
DATASETS = "/api/v1/datasets"
RUNS = "/api/v1/eval-runs"

JSONL = (
    b'{"input": "What is 2+2?", "expected_output": "4"}\n'
    b'{"input": "Capital of France?", "expected_output": "Paris"}\n'
)


@pytest.fixture(autouse=True)
def _mock_enqueue(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent any real broker contact; return a deterministic task id."""
    monkeypatch.setattr(
        eval_runs_router, "enqueue_eval_run", lambda run_id: "fake-task-id"
    )


async def _make_prereqs(client: AsyncClient) -> dict:
    suite = (
        await client.post(
            SUITES,
            json={"name": "Suite", "metrics": ["latency", "cost", "answer_relevance"]},
        )
    ).json()
    provider = (
        await client.post(
            PROVIDERS,
            json={
                "name": "GPT-4o",
                "provider": "openai",
                "model": "gpt-4o",
                "api_key": "sk-test-123456",
            },
        )
    ).json()
    dataset = (
        await client.post(
            f"{DATASETS}/upload",
            files={"file": ("data.jsonl", JSONL, "text/plain")},
            data={"name": "DS"},
        )
    ).json()["dataset"]
    return {"suite": suite, "provider": provider, "dataset": dataset}


@pytest.mark.asyncio
async def test_launch_creates_pending_run(client: AsyncClient) -> None:
    pre = await _make_prereqs(client)
    resp = await client.post(
        RUNS,
        json={
            "name": "PR #1",
            "suite_id": pre["suite"]["id"],
            "dataset_id": pre["dataset"]["id"],
            "provider_config_id": pre["provider"]["id"],
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["task_id"] == "fake-task-id"
    assert body["run"]["status"] == "pending"
    assert body["run"]["total_rows"] == 2


@pytest.mark.asyncio
async def test_launch_fails_missing_dataset(client: AsyncClient) -> None:
    pre = await _make_prereqs(client)
    resp = await client.post(
        RUNS,
        json={
            "suite_id": pre["suite"]["id"],
            "dataset_id": str(uuid.uuid4()),
            "provider_config_id": pre["provider"]["id"],
        },
    )
    assert resp.status_code == 404
    assert "Dataset" in resp.json()["error"]["message"]


@pytest.mark.asyncio
async def test_launch_fails_missing_provider(client: AsyncClient) -> None:
    pre = await _make_prereqs(client)
    resp = await client.post(
        RUNS,
        json={
            "suite_id": pre["suite"]["id"],
            "dataset_id": pre["dataset"]["id"],
            "provider_config_id": str(uuid.uuid4()),
        },
    )
    assert resp.status_code == 404
    assert "Provider" in resp.json()["error"]["message"]


@pytest.mark.asyncio
async def test_launch_fails_missing_suite(client: AsyncClient) -> None:
    pre = await _make_prereqs(client)
    resp = await client.post(
        RUNS,
        json={
            "suite_id": str(uuid.uuid4()),
            "dataset_id": pre["dataset"]["id"],
            "provider_config_id": pre["provider"]["id"],
        },
    )
    assert resp.status_code == 404
    assert "suite" in resp.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_run_status_and_list(client: AsyncClient) -> None:
    pre = await _make_prereqs(client)
    run = (
        await client.post(
            RUNS,
            json={
                "suite_id": pre["suite"]["id"],
                "dataset_id": pre["dataset"]["id"],
                "provider_config_id": pre["provider"]["id"],
            },
        )
    ).json()["run"]

    status = await client.get(f"{RUNS}/{run['id']}")
    assert status.status_code == 200
    assert status.json()["status"] == "pending"

    listing = await client.get(RUNS, params={"status": "pending"})
    assert listing.json()["total"] == 1


@pytest.mark.asyncio
async def test_stream_terminal_run_emits_and_closes(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    from sqlalchemy import select

    from app.models import EvalRun

    pre = await _make_prereqs(client)
    run = (
        await client.post(
            RUNS,
            json={
                "suite_id": pre["suite"]["id"],
                "dataset_id": pre["dataset"]["id"],
                "provider_config_id": pre["provider"]["id"],
            },
        )
    ).json()["run"]

    # Mark terminal so the stream emits one event and closes without sleeping.
    db_run = await db_session.scalar(
        select(EvalRun).where(EvalRun.id == uuid.UUID(run["id"]))
    )
    db_run.status = "completed"
    await db_session.commit()

    resp = await client.get(f"{RUNS}/{run['id']}/stream")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")
    assert "data:" in resp.text
    assert '"status":"completed"' in resp.text.replace(" ", "")


@pytest.mark.asyncio
async def test_results_pagination_and_export(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    pre = await _make_prereqs(client)
    run = (
        await client.post(
            RUNS,
            json={
                "suite_id": pre["suite"]["id"],
                "dataset_id": pre["dataset"]["id"],
                "provider_config_id": pre["provider"]["id"],
            },
        )
    ).json()["run"]

    # Insert a few results directly (worker is mocked out).
    for i in range(3):
        db_session.add(
            EvalResult(
                run_id=uuid.UUID(run["id"]),
                row_index=i,
                input=f"q{i}",
                actual_output=f"a{i}",
                scores={"answer_relevance": {"score": 0.5}},
                pass_fail={"answer_relevance": True},
                latency_ms=10,
                flagged=i == 0,
            )
        )
    await db_session.commit()

    paged = await client.get(f"{RUNS}/{run['id']}/results", params={"limit": 2})
    body = paged.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2

    flagged = await client.get(f"{RUNS}/{run['id']}/results", params={"flagged": "true"})
    assert flagged.json()["total"] == 1

    export = await client.get(f"{RUNS}/{run['id']}/export")
    assert export.status_code == 200
    assert len(export.json()["results"]) == 3
    assert export.json()["run"]["id"] == run["id"]


@pytest.mark.asyncio
async def test_cancel_run(client: AsyncClient) -> None:
    pre = await _make_prereqs(client)
    run = (
        await client.post(
            RUNS,
            json={
                "suite_id": pre["suite"]["id"],
                "dataset_id": pre["dataset"]["id"],
                "provider_config_id": pre["provider"]["id"],
            },
        )
    ).json()["run"]

    resp = await client.post(f"{RUNS}/{run['id']}/cancel")
    assert resp.status_code == 200
    assert resp.json()["run"]["status"] == "cancelled"
