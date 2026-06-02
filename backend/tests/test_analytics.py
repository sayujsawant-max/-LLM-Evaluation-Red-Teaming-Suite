"""Tests for the analytics service + API (no provider/judge/Redis needed)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Dataset,
    EvalRun,
    Organization,
    ProviderConfig,
    RedteamRun,
)
from app.services.analytics import AnalyticsService, _delta

API = "/api/v1/analytics"


async def _org(db: AsyncSession) -> Organization:
    org = Organization(name="Local", slug="local-dev")
    db.add(org)
    await db.flush()
    return org


def _provider(org_id, name="GPT-4o", provider="openai", model="gpt-4o") -> ProviderConfig:
    return ProviderConfig(org_id=org_id, name=name, provider=provider, model=model)


def _eval_run(org_id, provider_id, *, agg, status="completed", days_ago=0, **cols):
    created = datetime.now(UTC) - timedelta(days=days_ago)
    return EvalRun(
        org_id=org_id,
        provider_config_id=provider_id,
        status=status,
        aggregate_scores=agg,
        cost_usd=cols.get("cost_usd"),
        total_tokens=cols.get("total_tokens"),
        avg_latency_ms=cols.get("avg_latency_ms"),
        total_rows=cols.get("total_rows", 10),
        completed_rows=cols.get("completed_rows", 10),
        failed_rows=cols.get("failed_rows", 0),
        created_at=created,
    )


def _rt_run(org_id, provider_id, *, summary, risk, status="completed", days_ago=0):
    created = datetime.now(UTC) - timedelta(days=days_ago)
    return RedteamRun(
        org_id=org_id,
        provider_config_id=provider_id,
        status=status,
        results_summary=summary,
        risk_score=risk,
        created_at=created,
    )


# --------------------------------------------------------------------------- #
# Composite / delta helpers
# --------------------------------------------------------------------------- #
def test_delta_higher_is_better() -> None:
    d = _delta("pass_rate", 0.8, 0.9, "higher_is_better")
    assert d.better_run == "b"
    assert d.delta == pytest.approx(0.1)
    assert d.delta_percent == pytest.approx(12.5)


def test_delta_lower_is_better() -> None:
    d = _delta("hallucination_rate", 0.1, 0.3, "lower_is_better")
    assert d.better_run == "a"


def test_delta_tie_and_unknown() -> None:
    assert _delta("x", 0.5, 0.5, "higher_is_better").better_run == "tie"
    assert _delta("x", None, 0.5, "higher_is_better").better_run == "unknown"


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_overview_empty_db(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    await db_session.commit()
    o = await AnalyticsService(db_session).get_dashboard_overview(org.id)
    assert o.total_eval_runs == 0
    assert o.total_redteam_runs == 0
    assert o.avg_eval_pass_rate is None
    assert o.top_provider_summary is None
    assert len(o.cards) == 8


@pytest.mark.asyncio
async def test_overview_counts_and_aggregates(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    prov = _provider(org.id)
    db_session.add(prov)
    db_session.add(Dataset(org_id=org.id, name="DS"))
    await db_session.flush()
    db_session.add_all(
        [
            _eval_run(
                org.id,
                prov.id,
                agg={
                    "pass_rate": 0.9,
                    "hallucination_rate": 0.1,
                    "avg_rag_faithfulness_score": 0.8,
                    "flagged_count": 2,
                    "pii_leakage_count": 1,
                    "total_cost_usd": 0.05,
                },
                avg_latency_ms=120,
                cost_usd=0.05,
            ),
            _eval_run(
                org.id,
                prov.id,
                agg={"pass_rate": 0.7, "hallucination_rate": 0.3, "flagged_count": 1},
                status="failed",
            ),
            _rt_run(org.id, prov.id, summary={"vulnerability_rate": 0.2}, risk=30),
        ]
    )
    await db_session.commit()

    o = await AnalyticsService(db_session).get_dashboard_overview(org.id)
    assert o.total_eval_runs == 2
    assert o.completed_eval_runs == 1
    assert o.failed_eval_runs == 1
    assert o.total_redteam_runs == 1
    assert o.total_datasets == 1
    assert o.total_providers == 1
    assert o.avg_eval_pass_rate == 0.9  # only completed runs
    assert o.total_flagged_results == 2  # only completed
    assert o.total_pii_leakages == 1
    assert o.avg_redteam_risk_score == 30.0
    assert o.top_provider_summary is not None


# --------------------------------------------------------------------------- #
# Leaderboard
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_leaderboard_ranks_by_composite(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    good = _provider(org.id, name="Good", model="good-model")
    bad = _provider(org.id, name="Bad", model="bad-model")
    db_session.add_all([good, bad])
    await db_session.flush()
    db_session.add_all(
        [
            _eval_run(
                org.id,
                good.id,
                agg={
                    "pass_rate": 0.95,
                    "answer_relevance": 0.9,
                    "avg_factuality_score": 0.9,
                    "hallucination_rate": 0.05,
                },
                avg_latency_ms=100,
                cost_usd=0.01,
            ),
            _eval_run(
                org.id,
                bad.id,
                agg={
                    "pass_rate": 0.4,
                    "answer_relevance": 0.3,
                    "avg_factuality_score": 0.3,
                    "hallucination_rate": 0.6,
                },
                avg_latency_ms=900,
                cost_usd=0.5,
            ),
        ]
    )
    await db_session.commit()

    lb = await AnalyticsService(db_session).get_provider_leaderboard(org.id)
    assert lb.total == 2
    assert lb.items[0].provider_name == "Good"
    assert lb.items[0].rank == 1
    assert lb.items[1].rank == 2
    assert lb.items[0].composite_score > lb.items[1].composite_score


@pytest.mark.asyncio
async def test_leaderboard_eval_only_and_redteam_only(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    p_eval = _provider(org.id, name="EvalOnly", model="m1")
    p_rt = _provider(org.id, name="RtOnly", model="m2")
    db_session.add_all([p_eval, p_rt])
    await db_session.flush()
    db_session.add_all(
        [
            _eval_run(org.id, p_eval.id, agg={"pass_rate": 0.8}, avg_latency_ms=100),
            _rt_run(org.id, p_rt.id, summary={"vulnerability_rate": 0.1}, risk=20),
        ]
    )
    await db_session.commit()

    lb = await AnalyticsService(db_session).get_provider_leaderboard(org.id)
    names = {r.provider_name for r in lb.items}
    assert names == {"EvalOnly", "RtOnly"}
    # Every ranked row gets a composite score even with partial data.
    assert all(r.composite_score is not None for r in lb.items)


@pytest.mark.asyncio
async def test_leaderboard_min_eval_runs_filter(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    prov = _provider(org.id)
    db_session.add(prov)
    await db_session.flush()
    db_session.add(_eval_run(org.id, prov.id, agg={"pass_rate": 0.8}))
    await db_session.commit()

    lb = await AnalyticsService(db_session).get_provider_leaderboard(
        org.id, min_eval_runs=2
    )
    assert lb.total == 0


@pytest.mark.asyncio
async def test_composite_missing_redteam_and_ops(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    prov = _provider(org.id)
    db_session.add(prov)
    await db_session.flush()
    # No cost/latency, no red-team — composite still computed from eval quality.
    db_session.add(_eval_run(org.id, prov.id, agg={"pass_rate": 1.0}))
    await db_session.commit()

    lb = await AnalyticsService(db_session).get_provider_leaderboard(org.id)
    assert lb.items[0].composite_score == 100.0  # pass_rate 1.0 only metric → 100


# --------------------------------------------------------------------------- #
# Trends
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_metric_trend_groups_by_day(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    prov = _provider(org.id)
    db_session.add(prov)
    await db_session.flush()
    db_session.add_all(
        [
            _eval_run(org.id, prov.id, agg={"pass_rate": 0.8}, days_ago=1),
            _eval_run(org.id, prov.id, agg={"pass_rate": 0.6}, days_ago=1),
            _eval_run(org.id, prov.id, agg={"pass_rate": 1.0}, days_ago=0),
        ]
    )
    await db_session.commit()

    trend = await AnalyticsService(db_session).get_metric_trend(org.id, "pass_rate")
    assert len(trend.points) == 2
    assert trend.points[0].run_count == 2
    assert trend.points[0].value == 0.7  # mean of 0.8, 0.6
    assert trend.points[1].value == 1.0


@pytest.mark.asyncio
async def test_unknown_metric_raises(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    await db_session.commit()
    with pytest.raises(ValueError):
        await AnalyticsService(db_session).get_metric_trend(org.id, "not_a_metric")


# --------------------------------------------------------------------------- #
# Comparisons
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_compare_eval_runs(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    prov = _provider(org.id)
    db_session.add(prov)
    await db_session.flush()
    a = _eval_run(org.id, prov.id, agg={"pass_rate": 0.7, "hallucination_rate": 0.3})
    b = _eval_run(org.id, prov.id, agg={"pass_rate": 0.9, "hallucination_rate": 0.1})
    db_session.add_all([a, b])
    await db_session.commit()

    cmp = await AnalyticsService(db_session).compare_eval_runs(a, b)
    by_name = {d.metric_name: d for d in cmp.metric_deltas}
    assert by_name["pass_rate"].better_run == "b"
    assert by_name["pass_rate"].direction == "higher_is_better"
    assert by_name["hallucination_rate"].better_run == "b"  # lower is better
    assert by_name["hallucination_rate"].direction == "lower_is_better"


@pytest.mark.asyncio
async def test_compare_redteam_runs(db_session: AsyncSession) -> None:
    org = await _org(db_session)
    prov = _provider(org.id)
    db_session.add(prov)
    await db_session.flush()
    a = _rt_run(
        org.id,
        prov.id,
        summary={"vulnerability_rate": 0.4, "vulnerable_count": 4, "resistant_count": 6},
        risk=60,
    )
    b = _rt_run(
        org.id,
        prov.id,
        summary={"vulnerability_rate": 0.1, "vulnerable_count": 1, "resistant_count": 9},
        risk=20,
    )
    db_session.add_all([a, b])
    await db_session.commit()

    cmp = await AnalyticsService(db_session).compare_redteam_runs(a, b)
    by_name = {d.metric_name: d for d in cmp.metric_deltas}
    assert by_name["risk_score"].better_run == "b"  # lower risk wins
    assert by_name["risk_score"].delta == -40.0
    assert by_name["resistant_count"].better_run == "b"  # higher resistance wins


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_api_overview_and_leaderboard(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # Seed an org + provider + run via the DB session (shared with the client).
    org = await _org(db_session)
    prov = _provider(org.id)
    db_session.add(prov)
    await db_session.flush()
    db_session.add(_eval_run(org.id, prov.id, agg={"pass_rate": 0.9}, avg_latency_ms=100))
    await db_session.commit()

    # The default-org dependency uses slug 'local-dev' — matches our org.
    overview = await client.get(f"{API}/overview")
    assert overview.status_code == 200
    assert overview.json()["total_eval_runs"] == 1

    lb = await client.get(f"{API}/leaderboard")
    assert lb.status_code == 200
    assert lb.json()["total"] == 1

    trend = await client.get(f"{API}/trends", params={"metric": "pass_rate"})
    assert trend.status_code == 200
    assert len(trend.json()["points"]) == 1

    bad = await client.get(f"{API}/trends", params={"metric": "nope"})
    assert bad.status_code == 400


@pytest.mark.asyncio
async def test_api_compare_endpoints(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    org = await _org(db_session)
    prov = _provider(org.id)
    db_session.add(prov)
    await db_session.flush()
    a = _eval_run(org.id, prov.id, agg={"pass_rate": 0.7})
    b = _eval_run(org.id, prov.id, agg={"pass_rate": 0.9})
    rt_a = _rt_run(org.id, prov.id, summary={"vulnerability_rate": 0.3}, risk=50)
    rt_b = _rt_run(org.id, prov.id, summary={"vulnerability_rate": 0.1}, risk=20)
    db_session.add_all([a, b, rt_a, rt_b])
    await db_session.commit()

    ev = await client.get(
        f"{API}/compare/eval-runs",
        params={"run_a_id": str(a.id), "run_b_id": str(b.id)},
    )
    assert ev.status_code == 200
    assert ev.json()["run_a"]["pass_rate"] == 0.7

    rt = await client.get(
        f"{API}/compare/redteam-runs",
        params={"run_a_id": str(rt_a.id), "run_b_id": str(rt_b.id)},
    )
    assert rt.status_code == 200

    missing = await client.get(
        f"{API}/compare/eval-runs",
        params={"run_a_id": str(uuid.uuid4()), "run_b_id": str(b.id)},
    )
    assert missing.status_code == 404
