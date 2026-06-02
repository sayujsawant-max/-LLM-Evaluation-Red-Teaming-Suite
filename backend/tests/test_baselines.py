"""Tests for the baseline service + API (offline)."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EvalRun, Organization, ProviderConfig
from app.services.baselines import BaselineError, BaselineService

API = "/api/v1/baselines"


async def _org(db: AsyncSession) -> Organization:
    org = Organization(name="Local", slug="local-dev")
    db.add(org)
    await db.flush()
    return org


def _run(org_id, *, agg, status="completed", **cols) -> EvalRun:
    return EvalRun(
        org_id=org_id,
        status=status,
        aggregate_scores=agg,
        avg_latency_ms=cols.get("avg_latency_ms", 100),
        cost_usd=cols.get("cost_usd", 0.02),
        total_tokens=cols.get("total_tokens", 1000),
        total_rows=cols.get("total_rows", 10),
        completed_rows=cols.get("completed_rows", 10),
        failed_rows=cols.get("failed_rows", 0),
    )


# --------------------------------------------------------------------------- #
# Service
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_create_baseline_from_completed_run(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.9, "hallucination_rate": 0.1})
    db_session.add(run)
    await db_session.commit()

    svc = BaselineService(db_session)
    b = await svc.create_baseline(org.id, run.id, "v1")
    assert b.name == "v1"
    assert b.run_id == run.id
    assert b.pinned_scores["metrics"]["pass_rate"] == 0.9
    assert b.pinned_scores["eval_run_id"] == str(run.id)


@pytest.mark.asyncio
async def test_cannot_baseline_non_completed_run(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.9}, status="running")
    db_session.add(run)
    await db_session.commit()
    with pytest.raises(BaselineError):
        await BaselineService(db_session).create_baseline(org.id, run.id, "v1")


@pytest.mark.asyncio
async def test_list_and_delete_baseline(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.9})
    db_session.add(run)
    await db_session.commit()
    svc = BaselineService(db_session)
    b = await svc.create_baseline(org.id, run.id, "v1")
    assert len(await svc.list_baselines(org.id)) == 1
    await svc.delete_baseline(org.id, b.id)
    assert len(await svc.list_baselines(org.id)) == 0


@pytest.mark.asyncio
async def test_compare_run_to_baseline(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    base_run = _run(org.id, agg={"pass_rate": 0.9, "hallucination_rate": 0.1})
    new_run = _run(org.id, agg={"pass_rate": 0.7, "hallucination_rate": 0.3})
    db_session.add_all([base_run, new_run])
    await db_session.commit()

    svc = BaselineService(db_session)
    b = await svc.create_baseline(org.id, base_run.id, "v1")
    cmp = await svc.compare_run_to_baseline(org.id, b.id, new_run.id)
    by = {d.metric: d for d in cmp.metric_deltas}
    # pass_rate dropped 0.9 -> 0.7 => regression (baseline better)
    assert by["pass_rate"].better == "baseline"
    assert by["pass_rate"].regressed is True
    assert "pass_rate" in cmp.regressed_metrics
    # hallucination_rate rose 0.1 -> 0.3 (lower better) => regression
    assert by["hallucination_rate"].regressed is True


@pytest.mark.asyncio
async def test_compare_handles_missing_metric(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    base_run = _run(org.id, agg={"pass_rate": 0.9})  # no rag metric
    new_run = _run(org.id, agg={"pass_rate": 0.9, "avg_rag_faithfulness_score": 0.8})
    db_session.add_all([base_run, new_run])
    await db_session.commit()
    svc = BaselineService(db_session)
    b = await svc.create_baseline(org.id, base_run.id, "v1")
    cmp = await svc.compare_run_to_baseline(org.id, b.id, new_run.id)
    rag = next(d for d in cmp.metric_deltas if d.metric == "avg_rag_faithfulness_score")
    assert rag.better == "unknown"  # baseline lacks the metric
    assert rag.delta is None


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_api_baseline_lifecycle(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    org = await _org(db_session)
    db_session.add(ProviderConfig(org_id=org.id, name="P", provider="openai", model="m"))
    run = _run(org.id, agg={"pass_rate": 0.95})
    db_session.add(run)
    await db_session.commit()

    created = await client.post(API, json={"run_id": str(run.id), "name": "v1"})
    assert created.status_code == 201, created.text
    bid = created.json()["id"]

    listing = await client.get(API)
    assert listing.json()["total"] == 1

    cmp = await client.get(f"{API}/{bid}/compare/{run.id}")
    assert cmp.status_code == 200
    assert cmp.json()["baseline_id"] == bid

    deleted = await client.delete(f"{API}/{bid}")
    assert deleted.status_code == 204


@pytest.mark.asyncio
async def test_api_baseline_rejects_running(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.9}, status="running")
    db_session.add(run)
    await db_session.commit()
    resp = await client.post(API, json={"run_id": str(run.id), "name": "v1"})
    assert resp.status_code == 400

    missing = await client.post(API, json={"run_id": str(uuid.uuid4()), "name": "v1"})
    assert missing.status_code == 404
