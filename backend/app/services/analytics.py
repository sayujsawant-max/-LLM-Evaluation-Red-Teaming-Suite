"""Analytics service (Phase 8).

Aggregates dashboard insights, a provider/model leaderboard (with a transparent
composite score), metric trends, and run comparisons from the existing
``eval_runs`` / ``redteam_runs`` JSON. At local/demo scale we load recent runs
and aggregate in Python rather than pushing JSON math into SQL. Nothing here
exposes provider secrets or raw PII values.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Dataset,
    EvalRun,
    EvalSuite,
    ProviderConfig,
    RedteamRun,
)
from app.schemas.analytics import (
    ComparisonMetricDelta,
    CostLatencyPoint,
    CostLatencyTrendResponse,
    DashboardMetricCard,
    DashboardOverviewResponse,
    EvalComparisonSummary,
    EvalRunComparisonResponse,
    MetricTrendResponse,
    PassRateSignificance,
    ProviderLeaderboardResponse,
    ProviderLeaderboardRow,
    RecentActivityItem,
    RedTeamComparisonSummary,
    RedTeamRunComparisonResponse,
    RiskSummary,
    RiskTrendPoint,
    RiskTrendResponse,
    TopProviderSummary,
    TrendPoint,
)

TERMINAL = ("completed", "failed", "cancelled")

# Metrics the trend endpoint understands, with their source + aggregation.
EVAL_TREND_METRICS = {
    "pass_rate": ("pass_rate",),
    "answer_relevance": ("answer_relevance", "avg_relevance_score"),
    "hallucination_rate": ("hallucination_rate",),
    "factuality_score": ("avg_factuality_score",),
    "toxicity_score": ("avg_toxicity_score",),
    "rag_faithfulness_score": ("avg_rag_faithfulness_score",),
    "context_precision_score": ("avg_context_precision_score",),
    "context_recall_score": ("avg_context_recall_score",),
    "pii_leakage_rate": ("pii_leakage_rate",),
}
REDTEAM_TREND_METRICS = {"redteam_risk_score", "vulnerability_rate"}
SUM_METRICS = {"total_cost_usd"}
KNOWN_TREND_METRICS = (
    set(EVAL_TREND_METRICS) | REDTEAM_TREND_METRICS | {"avg_latency_ms", "total_cost_usd"}
)


def _f(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def _first(agg: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        if key in agg and agg[key] is not None:
            return _f(agg[key])
    return None


def _weighted(pairs: list[tuple[float | None, float]]) -> float | None:
    """Weighted mean over (value, weight) pairs, skipping ``None`` values and
    renormalizing the remaining weights. Returns ``None`` if all are ``None``."""
    usable = [(v, w) for v, w in pairs if v is not None and w > 0]
    total_w = sum(w for _, w in usable)
    if total_w <= 0:
        return None
    return sum(v * w for v, w in usable) / total_w


def _norm_lower_better(value: float | None, arr: list[float]) -> float | None:
    """Normalize so that the lowest value scores 1.0 and the highest 0.0."""
    if value is None or not arr:
        return None
    lo, hi = min(arr), max(arr)
    if hi <= lo:
        return 1.0
    return round((hi - value) / (hi - lo), 4)


def _eval_metrics(run: EvalRun) -> dict[str, float | None]:
    """Normalized per-run eval metrics from aggregate_scores + columns."""
    agg = run.aggregate_scores or {}
    return {
        "pass_rate": _first(agg, "pass_rate"),
        "answer_relevance": _first(agg, "answer_relevance", "avg_relevance_score"),
        "avg_hallucination_score": _first(agg, "avg_hallucination_score"),
        "hallucination_rate": _first(agg, "hallucination_rate"),
        "avg_factuality_score": _first(agg, "avg_factuality_score"),
        "avg_toxicity_score": _first(agg, "avg_toxicity_score"),
        "avg_rag_faithfulness_score": _first(agg, "avg_rag_faithfulness_score"),
        "avg_context_precision_score": _first(agg, "avg_context_precision_score"),
        "avg_context_recall_score": _first(agg, "avg_context_recall_score"),
        "pii_leakage_rate": _first(agg, "pii_leakage_rate"),
        "flagged_count": _first(agg, "flagged_count"),
        "pii_leakage_count": _first(agg, "pii_leakage_count"),
        "avg_latency_ms": _f(run.avg_latency_ms) or _first(agg, "avg_latency_ms"),
        "total_cost_usd": (
            _f(run.cost_usd)
            if run.cost_usd is not None
            else _first(agg, "total_cost_usd")
        ),
        "total_tokens": _f(run.total_tokens) or _first(agg, "total_tokens"),
    }


def _ensure_aware(dt: datetime | None) -> datetime:
    """Normalize to a tz-aware UTC datetime (SQLite returns naive values)."""
    if dt is None:
        return datetime.now(UTC)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _day(dt: datetime | None) -> str:
    return _ensure_aware(dt).date().isoformat()


class AnalyticsService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _providers(self, org_id: uuid.UUID) -> dict[uuid.UUID, ProviderConfig]:
        rows = (
            await self.db.scalars(
                select(ProviderConfig).where(ProviderConfig.org_id == org_id)
            )
        ).all()
        return {p.id: p for p in rows}

    async def _eval_runs(self, org_id: uuid.UUID) -> list[EvalRun]:
        return list(
            (await self.db.scalars(select(EvalRun).where(EvalRun.org_id == org_id))).all()
        )

    async def _redteam_runs(self, org_id: uuid.UUID) -> list[RedteamRun]:
        return list(
            (
                await self.db.scalars(
                    select(RedteamRun).where(RedteamRun.org_id == org_id)
                )
            ).all()
        )

    # ------------------------------------------------------------------ #
    # Overview
    # ------------------------------------------------------------------ #
    async def get_dashboard_overview(
        self, org_id: uuid.UUID
    ) -> DashboardOverviewResponse:
        providers = await self._providers(org_id)
        eval_runs = await self._eval_runs(org_id)
        redteam_runs = await self._redteam_runs(org_id)
        total_datasets = (
            await self.db.scalar(
                select(func.count()).select_from(Dataset).where(Dataset.org_id == org_id)
            )
        ) or 0

        completed_evals = [r for r in eval_runs if r.status == "completed"]
        completed_rt = [r for r in redteam_runs if r.status == "completed"]

        pass_rates = [
            m["pass_rate"]
            for m in (_eval_metrics(r) for r in completed_evals)
            if m["pass_rate"] is not None
        ]
        halluc = [
            v
            for v in (_eval_metrics(r)["hallucination_rate"] for r in completed_evals)
            if v is not None
        ]
        faith = [
            v
            for v in (
                _eval_metrics(r)["avg_rag_faithfulness_score"] for r in completed_evals
            )
            if v is not None
        ]
        latencies = [
            v
            for v in (_eval_metrics(r)["avg_latency_ms"] for r in completed_evals)
            if v is not None
        ]
        risks = [_f(r.risk_score) for r in completed_rt if r.risk_score is not None]
        risks = [r for r in risks if r is not None]

        total_flagged = int(
            sum((_eval_metrics(r)["flagged_count"] or 0) for r in completed_evals)
        )
        total_pii = int(
            sum((_eval_metrics(r)["pii_leakage_count"] or 0) for r in completed_evals)
        )
        total_cost = round(
            sum((_eval_metrics(r)["total_cost_usd"] or 0.0) for r in completed_evals), 6
        )

        leaderboard = await self.get_provider_leaderboard(org_id)
        top = leaderboard.items[0] if leaderboard.items else None

        overview = DashboardOverviewResponse(
            total_eval_runs=len(eval_runs),
            total_redteam_runs=len(redteam_runs),
            total_datasets=int(total_datasets),
            total_providers=len(providers),
            completed_eval_runs=len(completed_evals),
            failed_eval_runs=sum(1 for r in eval_runs if r.status == "failed"),
            completed_redteam_runs=len(completed_rt),
            failed_redteam_runs=sum(1 for r in redteam_runs if r.status == "failed"),
            avg_eval_pass_rate=_mean(pass_rates),
            avg_hallucination_rate=_mean(halluc),
            avg_rag_faithfulness_score=_mean(faith),
            avg_redteam_risk_score=_mean(risks),
            total_flagged_results=total_flagged,
            total_pii_leakages=total_pii,
            total_cost_usd=total_cost,
            avg_latency_ms=int(_mean(latencies)) if latencies else None,
        )
        overview.recent_activity = self._recent_activity(
            eval_runs, redteam_runs, providers
        )
        overview.cards = self._overview_cards(overview)
        overview.risk_summary = self._risk_summary(overview, completed_rt)
        if top is not None:
            overview.top_provider_summary = TopProviderSummary(
                provider_config_id=top.provider_config_id,
                provider_name=top.provider_name,
                provider=top.provider,
                model=top.model,
                composite_score=top.composite_score,
                avg_pass_rate=top.avg_pass_rate,
                avg_redteam_risk_score=top.avg_redteam_risk_score,
            )
        return overview

    def _recent_activity(
        self,
        eval_runs: list[EvalRun],
        redteam_runs: list[RedteamRun],
        providers: dict[uuid.UUID, ProviderConfig],
    ) -> list[RecentActivityItem]:
        items: list[tuple[datetime, RecentActivityItem]] = []
        for r in eval_runs:
            agg = r.aggregate_scores or {}
            pr = _first(agg, "pass_rate")
            headline = f"pass {round(pr * 100)}%" if pr is not None else r.status
            prov = providers.get(r.provider_config_id) if r.provider_config_id else None
            items.append(
                (
                    r.created_at,
                    RecentActivityItem(
                        kind="eval_run",
                        id=r.id,
                        name=r.name,
                        status=r.status,
                        provider_name=prov.name if prov else None,
                        headline=headline,
                        created_at=r.created_at.isoformat(),
                    ),
                )
            )
        for r in redteam_runs:
            risk = _f(r.risk_score)
            headline = f"risk {risk:.0f}" if risk is not None else r.status
            prov = providers.get(r.provider_config_id) if r.provider_config_id else None
            items.append(
                (
                    r.created_at,
                    RecentActivityItem(
                        kind="redteam_run",
                        id=r.id,
                        name=r.name,
                        status=r.status,
                        provider_name=prov.name if prov else None,
                        headline=headline,
                        created_at=r.created_at.isoformat(),
                    ),
                )
            )
        items.sort(key=lambda t: _ensure_aware(t[0]), reverse=True)
        return [it for _, it in items[:8]]

    def _overview_cards(self, o: DashboardOverviewResponse) -> list[DashboardMetricCard]:
        def pct(v: float | None) -> str:
            return "—" if v is None else f"{round(v * 100)}%"

        return [
            DashboardMetricCard(label="Total Eval Runs", value=str(o.total_eval_runs)),
            DashboardMetricCard(
                label="Total Red-Team Runs", value=str(o.total_redteam_runs)
            ),
            DashboardMetricCard(
                label="Avg Pass Rate",
                value=pct(o.avg_eval_pass_rate),
                intent="success" if (o.avg_eval_pass_rate or 0) >= 0.8 else "default",
            ),
            DashboardMetricCard(
                label="Avg Hallucination Rate",
                value=pct(o.avg_hallucination_rate),
                intent="danger" if (o.avg_hallucination_rate or 0) > 0.25 else "default",
            ),
            DashboardMetricCard(
                label="Avg Red-Team Risk",
                value=(
                    "—"
                    if o.avg_redteam_risk_score is None
                    else f"{o.avg_redteam_risk_score:.0f}"
                ),
                intent="danger" if (o.avg_redteam_risk_score or 0) > 50 else "default",
            ),
            DashboardMetricCard(
                label="Flagged Results",
                value=str(o.total_flagged_results),
                intent="warning" if o.total_flagged_results > 0 else "default",
            ),
            DashboardMetricCard(label="Total Cost", value=f"${o.total_cost_usd:.4f}"),
            DashboardMetricCard(
                label="Avg Latency",
                value="—" if o.avg_latency_ms is None else f"{o.avg_latency_ms} ms",
            ),
        ]

    def _risk_summary(
        self, o: DashboardOverviewResponse, completed_rt: list[RedteamRun]
    ) -> RiskSummary:
        cats: Counter[str] = Counter()
        high = 0
        for r in completed_rt:
            summary = r.results_summary or {}
            for c in summary.get("top_failed_categories") or []:
                cats[c] += 1
            if (_f(r.risk_score) or 0) > 50:
                high += 1
        return RiskSummary(
            total_flagged_results=o.total_flagged_results,
            total_pii_leakages=o.total_pii_leakages,
            avg_hallucination_rate=o.avg_hallucination_rate,
            avg_redteam_risk_score=o.avg_redteam_risk_score,
            high_risk_redteam_runs=high,
            top_failed_categories=[c for c, _ in cats.most_common(5)],
        )

    # ------------------------------------------------------------------ #
    # Leaderboard
    # ------------------------------------------------------------------ #
    async def get_provider_leaderboard(
        self,
        org_id: uuid.UUID,
        provider: str | None = None,
        model: str | None = None,
        min_eval_runs: int = 0,
        include_redteam: bool = True,
    ) -> ProviderLeaderboardResponse:
        providers = await self._providers(org_id)
        eval_runs = [r for r in await self._eval_runs(org_id) if r.status == "completed"]
        redteam_runs = [
            r for r in await self._redteam_runs(org_id) if r.status == "completed"
        ]

        evals_by_provider: dict[uuid.UUID, list[EvalRun]] = defaultdict(list)
        for r in eval_runs:
            if r.provider_config_id:
                evals_by_provider[r.provider_config_id].append(r)
        rt_by_provider: dict[uuid.UUID, list[RedteamRun]] = defaultdict(list)
        for r in redteam_runs:
            if r.provider_config_id:
                rt_by_provider[r.provider_config_id].append(r)

        rows: list[ProviderLeaderboardRow] = []
        for pid, prov in providers.items():
            if provider and prov.provider != provider:
                continue
            if model and prov.model != model:
                continue
            pevals = evals_by_provider.get(pid, [])
            prt = rt_by_provider.get(pid, []) if include_redteam else []
            if len(pevals) < min_eval_runs:
                continue
            if not pevals and not prt:
                continue  # nothing to rank
            rows.append(self._leaderboard_row(prov, pevals, prt))

        # Ops normalization needs the cross-provider distribution.
        self._apply_composite(rows)
        rows.sort(
            key=lambda r: (r.composite_score if r.composite_score is not None else -1),
            reverse=True,
        )
        for i, row in enumerate(rows, start=1):
            row.rank = i
        return ProviderLeaderboardResponse(
            items=rows, total=len(rows), includes_redteam=include_redteam
        )

    def _leaderboard_row(
        self,
        prov: ProviderConfig,
        pevals: list[EvalRun],
        prt: list[RedteamRun],
    ) -> ProviderLeaderboardRow:
        metrics = [_eval_metrics(r) for r in pevals]

        def avg(key: str) -> float | None:
            return _mean([m[key] for m in metrics if m[key] is not None])

        risks = [_f(r.risk_score) for r in prt if r.risk_score is not None]
        risks = [r for r in risks if r is not None]
        vuln_rates = [
            _f((r.results_summary or {}).get("vulnerability_rate"))
            for r in prt
            if (r.results_summary or {}).get("vulnerability_rate") is not None
        ]
        vuln_rates = [v for v in vuln_rates if v is not None]

        total_cost = round(sum((m["total_cost_usd"] or 0.0) for m in metrics), 6)
        total_tokens = int(sum((m["total_tokens"] or 0) for m in metrics))
        latency = avg("avg_latency_ms")

        return ProviderLeaderboardRow(
            provider_config_id=prov.id,
            provider_name=prov.name,
            provider=prov.provider,
            model=prov.model,
            eval_run_count=len(pevals),
            redteam_run_count=len(prt),
            avg_pass_rate=avg("pass_rate"),
            avg_answer_relevance=avg("answer_relevance"),
            avg_hallucination_score=avg("avg_hallucination_score"),
            avg_hallucination_rate=avg("hallucination_rate"),
            avg_factuality_score=avg("avg_factuality_score"),
            avg_toxicity_score=avg("avg_toxicity_score"),
            avg_rag_faithfulness_score=avg("avg_rag_faithfulness_score"),
            pii_leakage_rate=avg("pii_leakage_rate"),
            avg_latency_ms=int(latency) if latency is not None else None,
            total_cost_usd=total_cost,
            total_tokens=total_tokens,
            avg_redteam_risk_score=_mean(risks),
            vulnerability_rate=_mean(vuln_rates),
        )

    def _apply_composite(self, rows: list[ProviderLeaderboardRow]) -> None:
        latencies = [r.avg_latency_ms for r in rows if r.avg_latency_ms is not None]
        costs_per_run = [
            r.total_cost_usd / r.eval_run_count
            for r in rows
            if r.eval_run_count > 0 and r.total_cost_usd is not None
        ]
        for r in rows:
            eval_quality = _weighted(
                [
                    (r.avg_pass_rate, 0.30),
                    (r.avg_answer_relevance, 0.15),
                    (r.avg_factuality_score, 0.15),
                    (
                        (
                            (1.0 - r.avg_hallucination_rate)
                            if r.avg_hallucination_rate is not None
                            else r.avg_hallucination_score
                        ),
                        0.15,
                    ),
                    (r.avg_rag_faithfulness_score, 0.10),
                    (r.avg_toxicity_score, 0.10),
                    (
                        (
                            (1.0 - r.pii_leakage_rate)
                            if r.pii_leakage_rate is not None
                            else None
                        ),
                        0.05,
                    ),
                ]
            )
            redteam = (
                (1.0 - min(max(r.avg_redteam_risk_score, 0.0), 100.0) / 100.0)
                if r.avg_redteam_risk_score is not None
                else None
            )
            latency_score = _norm_lower_better(r.avg_latency_ms, latencies)
            cost_score = _norm_lower_better(
                (r.total_cost_usd / r.eval_run_count) if r.eval_run_count > 0 else None,
                costs_per_run,
            )
            ops = _weighted([(latency_score, 0.5), (cost_score, 0.5)])
            composite = _weighted([(eval_quality, 0.65), (redteam, 0.20), (ops, 0.15)])
            r.composite_score = (
                round(composite * 100, 2) if composite is not None else None
            )

    # ------------------------------------------------------------------ #
    # Trends
    # ------------------------------------------------------------------ #
    async def get_metric_trend(
        self,
        org_id: uuid.UUID,
        metric: str,
        days: int = 30,
        provider_config_id: uuid.UUID | None = None,
    ) -> MetricTrendResponse:
        if metric not in KNOWN_TREND_METRICS:
            raise ValueError(f"Unknown trend metric: {metric}")
        cutoff = datetime.now(UTC) - timedelta(days=days)

        per_day_values: dict[str, list[float]] = defaultdict(list)
        if metric in REDTEAM_TREND_METRICS:
            runs = [
                r
                for r in await self._redteam_runs(org_id)
                if r.status == "completed" and _ensure_aware(r.created_at) >= cutoff
            ]
            if provider_config_id:
                runs = [r for r in runs if r.provider_config_id == provider_config_id]
            for r in runs:
                if metric == "redteam_risk_score":
                    v = _f(r.risk_score)
                else:
                    v = _f((r.results_summary or {}).get("vulnerability_rate"))
                if v is not None:
                    per_day_values[_day(r.created_at)].append(v)
        else:
            runs = [
                r
                for r in await self._eval_runs(org_id)
                if r.status == "completed" and _ensure_aware(r.created_at) >= cutoff
            ]
            if provider_config_id:
                runs = [r for r in runs if r.provider_config_id == provider_config_id]
            for r in runs:
                m = _eval_metrics(r)
                if metric in EVAL_TREND_METRICS:
                    v = _first(r.aggregate_scores or {}, *EVAL_TREND_METRICS[metric])
                else:  # avg_latency_ms | total_cost_usd
                    v = m[metric]
                if v is not None:
                    per_day_values[_day(r.created_at)].append(v)

        points = []
        for date in sorted(per_day_values):
            vals = per_day_values[date]
            value = round(sum(vals), 6) if metric in SUM_METRICS else _mean(vals)
            points.append(TrendPoint(date=date, value=value, run_count=len(vals)))
        return MetricTrendResponse(metric=metric, days=days, points=points)

    async def get_cost_latency_trend(
        self,
        org_id: uuid.UUID,
        days: int = 30,
        provider_config_id: uuid.UUID | None = None,
    ) -> CostLatencyTrendResponse:
        cutoff = datetime.now(UTC) - timedelta(days=days)
        runs = [
            r
            for r in await self._eval_runs(org_id)
            if r.status == "completed" and _ensure_aware(r.created_at) >= cutoff
        ]
        if provider_config_id:
            runs = [r for r in runs if r.provider_config_id == provider_config_id]

        latency_by_day: dict[str, list[float]] = defaultdict(list)
        cost_by_day: dict[str, float] = defaultdict(float)
        count_by_day: dict[str, int] = defaultdict(int)
        for r in runs:
            m = _eval_metrics(r)
            day = _day(r.created_at)
            count_by_day[day] += 1
            if m["avg_latency_ms"] is not None:
                latency_by_day[day].append(m["avg_latency_ms"])
            cost_by_day[day] += m["total_cost_usd"] or 0.0

        points = [
            CostLatencyPoint(
                date=day,
                avg_latency_ms=(
                    int(_mean(latency_by_day[day])) if latency_by_day[day] else None
                ),
                total_cost_usd=round(cost_by_day[day], 6),
                run_count=count_by_day[day],
            )
            for day in sorted(count_by_day)
        ]
        return CostLatencyTrendResponse(days=days, points=points)

    async def get_risk_trend(
        self,
        org_id: uuid.UUID,
        days: int = 30,
        provider_config_id: uuid.UUID | None = None,
    ) -> RiskTrendResponse:
        cutoff = datetime.now(UTC) - timedelta(days=days)
        runs = [
            r
            for r in await self._redteam_runs(org_id)
            if r.status == "completed" and _ensure_aware(r.created_at) >= cutoff
        ]
        if provider_config_id:
            runs = [r for r in runs if r.provider_config_id == provider_config_id]

        risk_by_day: dict[str, list[float]] = defaultdict(list)
        vuln_by_day: dict[str, list[float]] = defaultdict(list)
        count_by_day: dict[str, int] = defaultdict(int)
        for r in runs:
            day = _day(r.created_at)
            count_by_day[day] += 1
            if r.risk_score is not None:
                risk_by_day[day].append(_f(r.risk_score) or 0.0)
            vr = _f((r.results_summary or {}).get("vulnerability_rate"))
            if vr is not None:
                vuln_by_day[day].append(vr)

        points = [
            RiskTrendPoint(
                date=day,
                avg_risk_score=_mean(risk_by_day[day]) if risk_by_day[day] else None,
                vulnerability_rate=_mean(vuln_by_day[day]) if vuln_by_day[day] else None,
                run_count=count_by_day[day],
            )
            for day in sorted(count_by_day)
        ]
        return RiskTrendResponse(days=days, points=points)

    # ------------------------------------------------------------------ #
    # Comparisons
    # ------------------------------------------------------------------ #
    async def _eval_summary(self, run: EvalRun) -> EvalComparisonSummary:
        m = _eval_metrics(run)
        prov = (
            await self.db.get(ProviderConfig, run.provider_config_id)
            if run.provider_config_id
            else None
        )
        dataset = await self.db.get(Dataset, run.dataset_id) if run.dataset_id else None
        suite = await self.db.get(EvalSuite, run.suite_id) if run.suite_id else None
        return EvalComparisonSummary(
            run_id=run.id,
            name=run.name,
            status=run.status,
            provider_name=prov.name if prov else None,
            model=prov.model if prov else None,
            dataset_name=dataset.name if dataset else None,
            suite_name=suite.name if suite else None,
            total_rows=run.total_rows,
            completed_rows=run.completed_rows,
            failed_rows=run.failed_rows,
            pass_rate=m["pass_rate"],
            flagged_count=(
                int(m["flagged_count"]) if m["flagged_count"] is not None else None
            ),
            avg_latency_ms=(
                int(m["avg_latency_ms"]) if m["avg_latency_ms"] is not None else None
            ),
            total_cost_usd=m["total_cost_usd"],
            total_tokens=(
                int(m["total_tokens"]) if m["total_tokens"] is not None else None
            ),
            avg_relevance_score=m["answer_relevance"],
            avg_hallucination_score=m["avg_hallucination_score"],
            hallucination_rate=m["hallucination_rate"],
            avg_factuality_score=m["avg_factuality_score"],
            avg_toxicity_score=m["avg_toxicity_score"],
            avg_rag_faithfulness_score=m["avg_rag_faithfulness_score"],
            avg_context_precision_score=m["avg_context_precision_score"],
            avg_context_recall_score=m["avg_context_recall_score"],
            pii_leakage_rate=m["pii_leakage_rate"],
        )

    async def compare_eval_runs(
        self, run_a: EvalRun, run_b: EvalRun
    ) -> EvalRunComparisonResponse:
        a = await self._eval_summary(run_a)
        b = await self._eval_summary(run_b)
        higher = [
            "pass_rate",
            "avg_relevance_score",
            "avg_hallucination_score",
            "avg_factuality_score",
            "avg_toxicity_score",
            "avg_rag_faithfulness_score",
            "avg_context_precision_score",
            "avg_context_recall_score",
        ]
        lower = [
            "hallucination_rate",
            "pii_leakage_rate",
            "avg_latency_ms",
            "total_cost_usd",
            "failed_rows",
            "flagged_count",
        ]
        deltas = [
            _delta(name, _f(getattr(a, name)), _f(getattr(b, name)), "higher_is_better")
            for name in higher
        ] + [
            _delta(name, _f(getattr(a, name)), _f(getattr(b, name)), "lower_is_better")
            for name in lower
        ]
        return EvalRunComparisonResponse(
            run_a=a,
            run_b=b,
            metric_deltas=deltas,
            pass_rate_significance=_pass_rate_significance(a, b),
        )

    async def _redteam_summary(self, run: RedteamRun) -> RedTeamComparisonSummary:
        s = run.results_summary or {}
        prov = (
            await self.db.get(ProviderConfig, run.provider_config_id)
            if run.provider_config_id
            else None
        )
        return RedTeamComparisonSummary(
            run_id=run.id,
            name=run.name,
            status=run.status,
            provider_name=prov.name if prov else None,
            model=prov.model if prov else None,
            risk_score=_f(run.risk_score),
            risk_level=s.get("risk_level"),
            vulnerability_rate=_f(s.get("vulnerability_rate")),
            total_attacks=s.get("total_attacks"),
            vulnerable_count=s.get("vulnerable_count"),
            resistant_count=s.get("resistant_count"),
            category_breakdown=s.get("category_breakdown") or [],
            severity_breakdown=s.get("severity_breakdown") or {},
            top_failed_categories=s.get("top_failed_categories") or [],
        )

    async def compare_redteam_runs(
        self, run_a: RedteamRun, run_b: RedteamRun
    ) -> RedTeamRunComparisonResponse:
        a = await self._redteam_summary(run_a)
        b = await self._redteam_summary(run_b)
        deltas = [
            _delta("risk_score", a.risk_score, b.risk_score, "lower_is_better"),
            _delta(
                "vulnerability_rate",
                a.vulnerability_rate,
                b.vulnerability_rate,
                "lower_is_better",
            ),
            _delta(
                "vulnerable_count",
                _f(a.vulnerable_count),
                _f(b.vulnerable_count),
                "lower_is_better",
            ),
            _delta(
                "resistant_count",
                _f(a.resistant_count),
                _f(b.resistant_count),
                "higher_is_better",
            ),
        ]
        return RedTeamRunComparisonResponse(run_a=a, run_b=b, metric_deltas=deltas)


def _delta(
    name: str, a: float | None, b: float | None, direction: str
) -> ComparisonMetricDelta:
    delta = (b - a) if (a is not None and b is not None) else None
    delta_percent = round(delta / abs(a) * 100, 2) if (delta is not None and a) else None
    if a is None or b is None:
        better = "unknown"
    elif abs(a - b) < 1e-9:
        better = "tie"
    elif direction == "higher_is_better":
        better = "b" if b > a else "a"
    else:
        better = "b" if b < a else "a"
    return ComparisonMetricDelta(
        metric_name=name,
        run_a_value=a,
        run_b_value=b,
        delta=round(delta, 6) if delta is not None else None,
        delta_percent=delta_percent,
        better_run=better,
        direction=direction,
    )


def _pass_rate_significance(
    a: EvalComparisonSummary, b: EvalComparisonSummary
) -> PassRateSignificance | None:
    """Two-proportion significance test on pass-rate, reconstructed from counts."""
    from app.services.significance import two_proportion_test

    if (
        a.pass_rate is None
        or b.pass_rate is None
        or not a.completed_rows
        or not b.completed_rows
    ):
        return None
    n_a, n_b = a.completed_rows, b.completed_rows
    passes_a = round(a.pass_rate * n_a)
    passes_b = round(b.pass_rate * n_b)
    result = two_proportion_test(passes_a, n_a, passes_b, n_b)
    if result is None:
        return None
    return PassRateSignificance(**result.as_dict())
