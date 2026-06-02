# EvalForge AI — Regression Gates & Baselines (Phase 9)

CI gates let you **fail a build** when an LLM eval run breaches quality, safety,
cost, or latency thresholds — or regresses versus a pinned **baseline**.
Everything is computed from a completed eval run's `aggregate_scores`; gate
results contain only aggregate metrics (never secrets or raw PII), so they are
safe to post in PR comments.

## Concepts

- **Baseline** — a snapshot of a completed eval run's scores, pinned by name. A
  baseline stays valid even if the original run is deleted (the snapshot is
  stored in `baselines.pinned_scores`).
- **CI gate** — a named set of thresholds (+ optional regression checks against a
  baseline). Checking a run against a gate yields a pass/fail result with
  per-threshold detail and violations.

## Threshold keys

A gate's `thresholds` is a flat JSON map. `*_min` means *actual ≥ value*;
`*_max`/`*_count_max`/`*_rate_max` mean *actual ≤ value*. A threshold whose
metric is **absent** from the run is **skipped** (not a violation).

**Quality:** `pass_rate_min`, `answer_relevance_min`, `hallucination_score_min`,
`hallucination_rate_max`, `factuality_score_min`, `toxicity_score_min`,
`toxicity_failure_rate_max`, `refusal_correctness_score_min`.

**RAG / safety:** `rag_faithfulness_score_min`, `rag_faithfulness_error_rate_max`,
`context_precision_score_min`, `context_recall_score_min`, `pii_leakage_rate_max`,
`pii_leakage_count_max`.

**Ops:** `avg_latency_ms_max`, `total_cost_usd_max`, `total_tokens_max`,
`failed_rows_max`, `flagged_count_max`.

**Regression** (require `fail_on_regression` + a `baseline_id`):
`regression_delta_max` (default `0.10`), `pass_rate_regression_max_drop`,
`relevance_regression_max_drop`, `hallucination_rate_regression_max`,
`risk_regression_max_increase`.

## Baseline regression checks

When a gate has `fail_on_regression: true` and a `baseline_id`, the run is
compared to the baseline snapshot:

- **Generic** — for higher-is-better quality metrics (pass rate, relevance,
  factuality, groundedness, RAG faithfulness, context precision/recall, toxicity
  safety), a drop greater than `regression_delta_max` is a regression.
- **Dedicated** — `pass_rate_regression_max_drop` /
  `relevance_regression_max_drop` (max allowed drop) and
  `hallucination_rate_regression_max` (max allowed increase) override the generic
  check for their metric.

If `fail_on_regression` is `false`, regressions are still reported (and the
status becomes `warning`) but do not fail the gate.

## Severity rules

- **critical** — PII leakage / toxicity-failure threshold breached, or
  hallucination rate far above threshold (> threshold + 0.25).
- **high** — hallucination/factuality/RAG/refusal threshold breach, pass rate or
  relevance below threshold, or a scope mismatch.
- **medium** — latency / cost / token / failed-rows / flagged-rows breach, or a
  regression.
- **low** — reserved for minor/warning-like issues.

A gate **passes** when there are no violations. Status is `passed`,
`failed` (any violation), or `warning` (passes but has regressions when
`fail_on_regression` is off). Non-completed runs are rejected with `400`.

## API examples

```bash
# Pin a baseline from a completed run
curl -X POST localhost:8000/api/v1/baselines -H 'content-type: application/json' \
  -d '{"run_id":"<run>","name":"v1 baseline"}'

# Create a gate
curl -X POST localhost:8000/api/v1/ci-gates -H 'content-type: application/json' \
  -d '{"name":"Quality","thresholds":{"pass_rate_min":0.8,"pii_leakage_count_max":0},
       "fail_on_regression":true,"baseline_id":"<baseline>"}'

# Check a run against the gate
curl -X POST localhost:8000/api/v1/ci-gates/<gate>/check \
  -H 'content-type: application/json' -d '{"run_id":"<run>"}'

# Compare a run to a baseline
curl localhost:8000/api/v1/baselines/<baseline>/compare/<run>
```

## CLI usage

See [cli.md](cli.md). The short version:

```bash
evalforge baseline create --run-id <run> --name "v1 baseline"
evalforge gate check --gate-id <gate> --run-id <run>          # human output
evalforge gate check --gate-id <gate> --run-id <run> --json   # machine output
```

**Exit codes:** `0` gate passed · `1` gate failed · `2` request/error.

## GitHub Actions usage

`.github/workflows/llm-eval-gate.yml` is a template. It installs the CLI,
configures it from `EVALFORGE_API_URL` / `EVALFORGE_API_KEY` secrets, runs
`evalforge gate check … --json` (which exits non-zero and fails the job on a gate
failure), renders a PR scorecard with `evalforge report pr-comment`, and uploads
both as artifacts. `workflow_dispatch` inputs: `run_id`, `gate_id`.

## Limitations

- Gate checks read a single completed run's aggregates; they do not re-score rows.
- Regression weights/keys are fixed (documented above), not yet user-tunable
  beyond the threshold values.
- `risk_regression_max_increase` applies to red-team risk, which eval-run
  baselines don't carry, so it is skipped for eval-run gate checks.
- Auth is not implemented yet; the API key is accepted but not required.
