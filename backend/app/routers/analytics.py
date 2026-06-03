"""Analytics endpoints (Phase 8): dashboard overview, leaderboard, trends, and
run comparisons. All read-only; aggregates from existing eval/red-team runs."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_default_org
from app.errors import EvalForgeError, NotFoundError
from app.models import EvalRun, Organization, RedteamRun
from app.schemas.analytics import (
    CostLatencyTrendResponse,
    DashboardOverviewResponse,
    EvalRunComparisonResponse,
    MetricTrendResponse,
    ProviderLeaderboardResponse,
    RedTeamRunComparisonResponse,
    RiskTrendResponse,
)
from app.services.analytics import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


class ValidationError(EvalForgeError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "validation_error"


async def _owned_eval_run(
    run_id: uuid.UUID, db: AsyncSession, org: Organization
) -> EvalRun:
    run = await db.scalar(
        select(EvalRun).where(EvalRun.id == run_id, EvalRun.org_id == org.id)
    )
    if run is None:
        raise NotFoundError(f"Eval run {run_id} not found.")
    return run


async def _owned_redteam_run(
    run_id: uuid.UUID, db: AsyncSession, org: Organization
) -> RedteamRun:
    run = await db.scalar(
        select(RedteamRun).where(RedteamRun.id == run_id, RedteamRun.org_id == org.id)
    )
    if run is None:
        raise NotFoundError(f"Red-team run {run_id} not found.")
    return run


@router.get(
    "/overview",
    response_model=DashboardOverviewResponse,
    summary="Dashboard overview aggregates",
)
async def get_overview(
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> DashboardOverviewResponse:
    return await AnalyticsService(db).get_dashboard_overview(org.id)


@router.get(
    "/leaderboard",
    response_model=ProviderLeaderboardResponse,
    summary="Provider/model leaderboard ranked by composite score",
)
async def get_leaderboard(
    provider: str | None = None,
    model: str | None = None,
    min_eval_runs: int = Query(0, ge=0),
    include_redteam: bool = True,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ProviderLeaderboardResponse:
    return await AnalyticsService(db).get_provider_leaderboard(
        org.id,
        provider=provider,
        model=model,
        min_eval_runs=min_eval_runs,
        include_redteam=include_redteam,
    )


@router.get("/trends", response_model=MetricTrendResponse, summary="Metric trend by day")
async def get_trends(
    metric: str = Query(...),
    days: int = Query(30, ge=1, le=365),
    provider_config_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> MetricTrendResponse:
    try:
        return await AnalyticsService(db).get_metric_trend(
            org.id, metric, days=days, provider_config_id=provider_config_id
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc


@router.get(
    "/cost-latency",
    response_model=CostLatencyTrendResponse,
    summary="Cost + latency trend by day",
)
async def get_cost_latency(
    days: int = Query(30, ge=1, le=365),
    provider_config_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> CostLatencyTrendResponse:
    return await AnalyticsService(db).get_cost_latency_trend(
        org.id, days=days, provider_config_id=provider_config_id
    )


@router.get(
    "/risk-trend",
    response_model=RiskTrendResponse,
    summary="Red-team risk trend by day",
)
async def get_risk_trend(
    days: int = Query(30, ge=1, le=365),
    provider_config_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RiskTrendResponse:
    return await AnalyticsService(db).get_risk_trend(
        org.id, days=days, provider_config_id=provider_config_id
    )


@router.get(
    "/compare/eval-runs",
    response_model=EvalRunComparisonResponse,
    summary="Compare two eval runs",
)
async def compare_eval_runs(
    run_a_id: uuid.UUID = Query(...),
    run_b_id: uuid.UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalRunComparisonResponse:
    run_a = await _owned_eval_run(run_a_id, db, org)
    run_b = await _owned_eval_run(run_b_id, db, org)
    return await AnalyticsService(db).compare_eval_runs(run_a, run_b)


@router.post(
    "/compare/pairwise-eval-runs",
    summary="Head-to-head (A vs B) pairwise comparison of two eval runs",
)
async def pairwise_eval_runs(
    run_a_id: uuid.UUID = Query(...),
    run_b_id: uuid.UUID = Query(...),
    max_rows: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> dict:
    """Judge run A vs run B on shared rows (position-bias-mitigated).

    Makes real judge calls per shared row, so it's capped at ``max_rows``.
    """
    from app.services.pairwise import PairwiseService

    run_a = await _owned_eval_run(run_a_id, db, org)
    run_b = await _owned_eval_run(run_b_id, db, org)
    return await PairwiseService(db).compare_runs(run_a, run_b, max_rows=max_rows)


@router.get(
    "/compare/redteam-runs",
    response_model=RedTeamRunComparisonResponse,
    summary="Compare two red-team runs",
)
async def compare_redteam_runs(
    run_a_id: uuid.UUID = Query(...),
    run_b_id: uuid.UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamRunComparisonResponse:
    run_a = await _owned_redteam_run(run_a_id, db, org)
    run_b = await _owned_redteam_run(run_b_id, db, org)
    return await AnalyticsService(db).compare_redteam_runs(run_a, run_b)
