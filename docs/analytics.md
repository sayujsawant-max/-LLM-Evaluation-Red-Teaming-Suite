# EvalForge AI — Analytics, Leaderboard & Comparison (Phase 8)

Phase 8 turns EvalForge into a real evaluation platform: a dashboard, a
provider/model leaderboard with a transparent composite score, metric trends,
and side-by-side run comparison. Everything is aggregated **read-only** from the
existing `eval_runs.aggregate_scores` and `redteam_runs.results_summary` JSON —
no new tables. The service (`app/services/analytics.py`) loads recent runs and
aggregates in Python, which is fine at local/demo scale.

> Security: analytics never surface provider API keys or raw PII values — only
> counts and rates already computed by earlier phases.

## Dashboard metrics

`GET /api/v1/analytics/overview` returns:

- Counts: total / completed / failed eval & red-team runs, datasets, providers.
- Quality: `avg_eval_pass_rate`, `avg_hallucination_rate`,
  `avg_rag_faithfulness_score`.
- Safety: `avg_redteam_risk_score`, `total_flagged_results`,
  `total_pii_leakages`.
- Ops: `total_cost_usd`, `avg_latency_ms`.
- `cards` (8 pre-formatted metric cards), `recent_activity` (latest 8 eval +
  red-team runs), `top_provider_summary` (the #1 leaderboard row), and
  `risk_summary`.

Only **completed** runs contribute to averages; counts include all runs.

## Leaderboard calculation

`GET /api/v1/analytics/leaderboard` groups completed runs by `provider_config`,
averages each eval metric across that provider's runs (means over runs that have
the metric), sums cost/tokens, and averages red-team risk + vulnerability rate.
Rows are ranked by **composite score** (descending) and assigned a `rank`.

Filters: `provider`, `model`, `min_eval_runs` (default 0), `include_redteam`
(default true). A provider is included if it has at least one completed eval or
red-team run.

## Composite score formula

The composite score is a transparent, weighted blend normalized to **0–100**.

**Eval quality component** (weighted mean, 0–1):

| Sub-metric | Weight |
|---|---|
| Pass rate | 30% |
| Answer relevance | 15% |
| Factuality | 15% |
| Hallucination safety (`1 − hallucination_rate`, else groundedness) | 15% |
| RAG faithfulness | 10% |
| Toxicity safety | 10% |
| PII safety (`1 − pii_leakage_rate`) | 5% |

**Red-team component** = `1 − (risk_score / 100)`.

**Ops component** (0–1) = 50% latency score + 50% cost score, where each is
min-max normalized across the ranked providers so the **fastest/cheapest** scores
`1.0` and the slowest/most expensive `0.0` (cost uses cost-per-eval-run).

**Final blend:**

```
composite = 0.65 * eval_quality + 0.20 * redteam + 0.15 * ops   (then × 100)
```

**Fallbacks (graceful degradation):** any component or sub-metric that is missing
(`None`) is dropped and the remaining weights are **renormalized**. So a provider
with no red-team runs is scored on eval quality (0.65) + ops (0.15) renormalized;
a provider with no cost/latency is scored on eval quality + red-team; a brand-new
provider with a single `pass_rate` is scored on that alone. This means scores are
comparable in spirit but a provider evaluated on more dimensions has a more
robust score.

## Trend calculations

`GET /api/v1/analytics/trends?metric=…&days=30&provider_config_id=…` groups
completed runs by `created_at` **date** and returns points sorted ascending, each
with `date`, `value`, and `run_count`. Most metrics aggregate by **mean** per
day; `total_cost_usd` aggregates by **sum**.

Supported metrics: `pass_rate`, `answer_relevance`, `hallucination_rate`,
`factuality_score`, `toxicity_score`, `rag_faithfulness_score`,
`context_precision_score`, `context_recall_score`, `pii_leakage_rate`,
`avg_latency_ms`, `total_cost_usd` (from eval runs) and `redteam_risk_score`,
`vulnerability_rate` (from red-team runs). An unknown metric raises a `400`.

Dedicated endpoints: `GET /analytics/cost-latency` (latency mean + cost sum per
day) and `GET /analytics/risk-trend` (risk + vulnerability per day).

## Comparison logic

`GET /api/v1/analytics/compare/eval-runs?run_a_id=…&run_b_id=…` returns a summary
for each run plus `metric_deltas`. Each delta has `run_a_value`, `run_b_value`,
`delta` (= B − A), `delta_percent`, `direction`, and `better_run`
(`a` | `b` | `tie` | `unknown`).

Direction rules:

- **Higher is better:** pass rate, answer relevance, groundedness, factuality,
  toxicity safety, RAG faithfulness, context precision/recall.
- **Lower is better:** hallucination rate, PII leakage rate, latency, cost,
  failed rows, flagged count.

`GET /analytics/compare/redteam-runs` compares `risk_score`,
`vulnerability_rate`, `vulnerable_count` (lower better) and `resistant_count`
(higher better), and returns both runs' `category_breakdown`,
`severity_breakdown`, and `top_failed_categories` for side-by-side display.

### Pairwise (A vs B) comparison

`POST /analytics/compare/pairwise-eval-runs?run_a_id=…&run_b_id=…&max_rows=50`
runs an **arena-style** head-to-head: the judge picks a winner per shared row
(position-bias-mitigated — each row is judged in both orderings, and a verdict
that flips on swap is flagged and counted as a tie). It is a `POST` because the
judge is called per row, and is capped at `max_rows` (1–200). The response has a
`summary` (`wins_a`/`wins_b`/`ties`, win rates, `decisive_b_win_rate`, a
two-sided `p_value` from the binomial test on decisive comparisons, `significant`,
and `position_bias_count`) plus per-row `items`. The **Pairwise (A vs B)** tab on
the `/compare` page surfaces this: win/tie stat cards, a significance panel, and a
per-row verdict table with winner and position-bias badges.

## Limitations

- Python-side aggregation loads all of an org's runs; fine for demo scale but a
  large deployment would push this into SQL / a materialized rollup.
- Trends bucket by **calendar day** in UTC; sparse days simply have fewer points.
- Composite weights are fixed (documented above); they are not yet user-tunable.
- Ops normalization is **relative** to the current leaderboard set, so adding a
  much faster/cheaper provider can shift everyone's ops score.
- A run still `running` is excluded from averages until it completes.
