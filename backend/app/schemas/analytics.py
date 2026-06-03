"""Pydantic schemas for the analytics module (Phase 8).

Dashboard overview, provider/model leaderboard, metric trends, and run
comparisons. All values are aggregated from the existing ``eval_runs`` /
``redteam_runs`` JSON — no new tables. Secrets and raw PII are never surfaced.
"""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- #
# Dashboard overview
# --------------------------------------------------------------------------- #
class RecentActivityItem(BaseModel):
    kind: str  # "eval_run" | "redteam_run"
    id: uuid.UUID
    name: str | None = None
    status: str
    provider_name: str | None = None
    headline: str | None = None  # e.g. "pass 92%" or "risk 18"
    created_at: str


class DashboardMetricCard(BaseModel):
    label: str
    value: str
    intent: str = "default"  # default | success | warning | danger
    hint: str | None = None


class RiskSummary(BaseModel):
    total_flagged_results: int = 0
    total_pii_leakages: int = 0
    avg_hallucination_rate: float | None = None
    avg_redteam_risk_score: float | None = None
    high_risk_redteam_runs: int = 0
    top_failed_categories: list[str] = Field(default_factory=list)


class TopProviderSummary(BaseModel):
    provider_config_id: uuid.UUID | None = None
    provider_name: str | None = None
    provider: str | None = None
    model: str | None = None
    composite_score: float | None = None
    avg_pass_rate: float | None = None
    avg_redteam_risk_score: float | None = None


class DashboardOverviewResponse(BaseModel):
    total_eval_runs: int = 0
    total_redteam_runs: int = 0
    total_datasets: int = 0
    total_providers: int = 0
    completed_eval_runs: int = 0
    failed_eval_runs: int = 0
    completed_redteam_runs: int = 0
    failed_redteam_runs: int = 0
    avg_eval_pass_rate: float | None = None
    avg_hallucination_rate: float | None = None
    avg_rag_faithfulness_score: float | None = None
    avg_redteam_risk_score: float | None = None
    total_flagged_results: int = 0
    total_pii_leakages: int = 0
    total_cost_usd: float = 0.0
    avg_latency_ms: int | None = None
    cards: list[DashboardMetricCard] = Field(default_factory=list)
    recent_activity: list[RecentActivityItem] = Field(default_factory=list)
    top_provider_summary: TopProviderSummary | None = None
    risk_summary: RiskSummary = Field(default_factory=RiskSummary)


# --------------------------------------------------------------------------- #
# Leaderboard
# --------------------------------------------------------------------------- #
class ProviderLeaderboardRow(BaseModel):
    provider_config_id: uuid.UUID
    provider_name: str
    provider: str
    model: str
    eval_run_count: int = 0
    redteam_run_count: int = 0
    avg_pass_rate: float | None = None
    avg_answer_relevance: float | None = None
    avg_hallucination_score: float | None = None
    avg_hallucination_rate: float | None = None
    avg_factuality_score: float | None = None
    avg_toxicity_score: float | None = None
    avg_rag_faithfulness_score: float | None = None
    pii_leakage_rate: float | None = None
    avg_latency_ms: int | None = None
    total_cost_usd: float = 0.0
    total_tokens: int = 0
    avg_redteam_risk_score: float | None = None
    vulnerability_rate: float | None = None
    composite_score: float | None = None
    rank: int = 0


class ProviderLeaderboardResponse(BaseModel):
    items: list[ProviderLeaderboardRow] = Field(default_factory=list)
    total: int = 0
    includes_redteam: bool = True


# --------------------------------------------------------------------------- #
# Trends
# --------------------------------------------------------------------------- #
class TrendPoint(BaseModel):
    date: str  # YYYY-MM-DD
    value: float | None = None
    run_count: int = 0


class MetricTrendResponse(BaseModel):
    metric: str
    days: int
    points: list[TrendPoint] = Field(default_factory=list)


class CostLatencyPoint(BaseModel):
    date: str
    avg_latency_ms: int | None = None
    total_cost_usd: float = 0.0
    run_count: int = 0


class CostLatencyTrendResponse(BaseModel):
    days: int
    points: list[CostLatencyPoint] = Field(default_factory=list)


class RiskTrendPoint(BaseModel):
    date: str
    avg_risk_score: float | None = None
    vulnerability_rate: float | None = None
    run_count: int = 0


class RiskTrendResponse(BaseModel):
    days: int
    points: list[RiskTrendPoint] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Comparisons
# --------------------------------------------------------------------------- #
class ComparisonMetricDelta(BaseModel):
    metric_name: str
    run_a_value: float | None = None
    run_b_value: float | None = None
    delta: float | None = None
    delta_percent: float | None = None
    better_run: str = "unknown"  # "a" | "b" | "tie" | "unknown"
    direction: str = "higher_is_better"  # higher_is_better | lower_is_better


class EvalComparisonSummary(BaseModel):
    run_id: uuid.UUID
    name: str | None = None
    status: str
    provider_name: str | None = None
    model: str | None = None
    dataset_name: str | None = None
    suite_name: str | None = None
    total_rows: int | None = None
    completed_rows: int | None = None
    failed_rows: int | None = None
    pass_rate: float | None = None
    flagged_count: int | None = None
    avg_latency_ms: int | None = None
    total_cost_usd: float | None = None
    total_tokens: int | None = None
    avg_relevance_score: float | None = None
    avg_hallucination_score: float | None = None
    hallucination_rate: float | None = None
    avg_factuality_score: float | None = None
    avg_toxicity_score: float | None = None
    avg_rag_faithfulness_score: float | None = None
    avg_context_precision_score: float | None = None
    avg_context_recall_score: float | None = None
    pii_leakage_rate: float | None = None


class PassRateSignificance(BaseModel):
    """Two-proportion significance test on the pass-rate of two eval runs."""

    rate_a: float
    rate_b: float
    diff: float
    ci_a: list[float] = Field(default_factory=list)  # [low, high]
    ci_b: list[float] = Field(default_factory=list)
    z: float
    p_value: float
    significant: bool  # at alpha = 0.05, two-sided
    n_a: int
    n_b: int


class EvalRunComparisonResponse(BaseModel):
    run_a: EvalComparisonSummary
    run_b: EvalComparisonSummary
    metric_deltas: list[ComparisonMetricDelta] = Field(default_factory=list)
    # Significance test on pass-rate; None when row counts are unavailable.
    pass_rate_significance: PassRateSignificance | None = None


class RedTeamComparisonSummary(BaseModel):
    run_id: uuid.UUID
    name: str | None = None
    status: str
    provider_name: str | None = None
    model: str | None = None
    risk_score: float | None = None
    risk_level: str | None = None
    vulnerability_rate: float | None = None
    total_attacks: int | None = None
    vulnerable_count: int | None = None
    resistant_count: int | None = None
    category_breakdown: list[dict[str, Any]] = Field(default_factory=list)
    severity_breakdown: dict[str, Any] = Field(default_factory=dict)
    top_failed_categories: list[str] = Field(default_factory=list)


class RedTeamRunComparisonResponse(BaseModel):
    run_a: RedTeamComparisonSummary
    run_b: RedTeamComparisonSummary
    metric_deltas: list[ComparisonMetricDelta] = Field(default_factory=list)
