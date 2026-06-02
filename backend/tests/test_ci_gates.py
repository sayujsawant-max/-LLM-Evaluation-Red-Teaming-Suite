"""Tests for the CI gate service + API (offline)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Baseline, EvalRun, Organization
from app.schemas.ci_gates import CIGateCreate, CIGateUpdate
from app.services.baselines import build_pinned_scores
from app.services.ci_gates import CIGateError, CIGateService

API = "/api/v1/ci-gates"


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


async def _baseline(db: AsyncSession, org_id, agg) -> Baseline:
    run = _run(org_id, agg=agg)
    db.add(run)
    await db.flush()
    baseline = Baseline(
        org_id=org_id, run_id=run.id, name="base", pinned_scores=build_pinned_scores(run)
    )
    db.add(baseline)
    await db.flush()
    return baseline


# --------------------------------------------------------------------------- #
# CRUD
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_gate_crud(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    await db_session.commit()
    svc = CIGateService(db_session)
    gate = await svc.create_gate(
        org.id, CIGateCreate(name="Quality", thresholds={"pass_rate_min": 0.8})
    )
    assert gate.name == "Quality"
    assert len(await svc.list_gates(org.id)) == 1

    updated = await svc.update_gate(
        org.id, gate.id, CIGateUpdate(is_active=False, name="Q2")
    )
    assert updated.is_active is False
    assert updated.name == "Q2"

    await svc.delete_gate(org.id, gate.id)
    assert len(await svc.list_gates(org.id)) == 0


# --------------------------------------------------------------------------- #
# Threshold checks
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_check_passes_when_thresholds_met(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.95, "hallucination_rate": 0.05})
    db_session.add(run)
    await db_session.flush()
    svc = CIGateService(db_session)
    gate = await svc.create_gate(
        org.id,
        CIGateCreate(
            name="Q",
            thresholds={"pass_rate_min": 0.8, "hallucination_rate_max": 0.2},
        ),
    )
    res = await svc.check_gate(org.id, gate.id, run.id)
    assert res.passed is True
    assert res.status == "passed"
    assert res.violations == []


@pytest.mark.asyncio
async def test_check_fails_pass_rate_below(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.5})
    db_session.add(run)
    await db_session.flush()
    svc = CIGateService(db_session)
    gate = await svc.create_gate(
        org.id, CIGateCreate(name="Q", thresholds={"pass_rate_min": 0.8})
    )
    res = await svc.check_gate(org.id, gate.id, run.id)
    assert res.passed is False
    assert res.status == "failed"
    assert res.violations[0].metric == "pass_rate"
    assert res.violations[0].severity == "high"


@pytest.mark.asyncio
async def test_check_fails_hallucination_rate_above(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"hallucination_rate": 0.5})
    db_session.add(run)
    await db_session.flush()
    svc = CIGateService(db_session)
    gate = await svc.create_gate(
        org.id, CIGateCreate(name="Q", thresholds={"hallucination_rate_max": 0.1})
    )
    res = await svc.check_gate(org.id, gate.id, run.id)
    assert res.passed is False
    # 0.5 > 0.1 + 0.25 => critical
    assert res.violations[0].severity == "critical"


@pytest.mark.asyncio
async def test_check_fails_pii_count(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pii_leakage_count": 3})
    db_session.add(run)
    await db_session.flush()
    svc = CIGateService(db_session)
    gate = await svc.create_gate(
        org.id, CIGateCreate(name="Safety", thresholds={"pii_leakage_count_max": 0})
    )
    res = await svc.check_gate(org.id, gate.id, run.id)
    assert res.passed is False
    assert res.violations[0].metric == "pii_leakage_count"
    assert res.violations[0].severity == "critical"


@pytest.mark.asyncio
async def test_check_skips_missing_metric(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.9})  # no rag metric present
    db_session.add(run)
    await db_session.flush()
    svc = CIGateService(db_session)
    gate = await svc.create_gate(
        org.id,
        CIGateCreate(
            name="Q",
            thresholds={"pass_rate_min": 0.8, "rag_faithfulness_score_min": 0.75},
        ),
    )
    res = await svc.check_gate(org.id, gate.id, run.id)
    assert res.passed is True  # missing metric is skipped, not a violation
    skipped = [t for t in res.threshold_results if t.passed is None]
    assert any(t.metric == "avg_rag_faithfulness_score" for t in skipped)


@pytest.mark.asyncio
async def test_check_rejects_non_completed(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.9}, status="running")
    db_session.add(run)
    await db_session.flush()
    svc = CIGateService(db_session)
    gate = await svc.create_gate(
        org.id, CIGateCreate(name="Q", thresholds={"pass_rate_min": 0.8})
    )
    with pytest.raises(CIGateError):
        await svc.check_gate(org.id, gate.id, run.id)


# --------------------------------------------------------------------------- #
# Regression
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_check_regression_vs_baseline(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    baseline = await _baseline(db_session, org.id, {"pass_rate": 0.9})
    run = _run(org.id, agg={"pass_rate": 0.7})  # dropped 0.2 > 0.10 default
    db_session.add(run)
    await db_session.flush()
    svc = CIGateService(db_session)
    gate = await svc.create_gate(
        org.id,
        CIGateCreate(
            name="Q",
            thresholds={"pass_rate_min": 0.5},  # threshold itself passes
            fail_on_regression=True,
            baseline_id=baseline.id,
        ),
    )
    res = await svc.check_gate(org.id, gate.id, run.id)
    assert res.passed is False  # fails on regression
    assert any(r.metric == "pass_rate" and r.regressed for r in res.regression_results)


@pytest.mark.asyncio
async def test_regression_warning_when_not_failing(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    baseline = await _baseline(db_session, org.id, {"pass_rate": 0.9})
    run = _run(org.id, agg={"pass_rate": 0.7})
    db_session.add(run)
    await db_session.flush()
    svc = CIGateService(db_session)
    gate = await svc.create_gate(
        org.id,
        CIGateCreate(
            name="Q",
            thresholds={"pass_rate_min": 0.5},
            fail_on_regression=False,  # don't fail, just warn
            baseline_id=baseline.id,
        ),
    )
    res = await svc.check_gate(org.id, gate.id, run.id)
    assert res.passed is True
    assert res.status == "warning"


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_api_gate_crud_and_check(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.95})
    db_session.add(run)
    await db_session.commit()

    created = await client.post(
        API, json={"name": "Q", "thresholds": {"pass_rate_min": 0.8}}
    )
    assert created.status_code == 201, created.text
    gid = created.json()["id"]

    listing = await client.get(API)
    assert listing.json()["total"] == 1

    check = await client.post(f"{API}/{gid}/check", json={"run_id": str(run.id)})
    assert check.status_code == 200
    assert check.json()["passed"] is True

    # Convenience endpoint for the CLI.
    conv = await client.post(f"{API}/check", json={"gate_id": gid, "run_id": str(run.id)})
    assert conv.status_code == 200
    assert conv.json()["gate_id"] == gid


@pytest.mark.asyncio
async def test_api_check_rejects_running(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    org = await _org(db_session)
    run = _run(org.id, agg={"pass_rate": 0.9}, status="running")
    db_session.add(run)
    await db_session.commit()
    gate = await client.post(
        API, json={"name": "Q", "thresholds": {"pass_rate_min": 0.8}}
    )
    gid = gate.json()["id"]
    res = await client.post(f"{API}/{gid}/check", json={"run_id": str(run.id)})
    assert res.status_code == 400
