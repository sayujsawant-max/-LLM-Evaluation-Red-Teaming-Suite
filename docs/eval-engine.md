# EvalForge AI — Core Eval Engine (Phase 4)

The eval engine benchmarks an LLM **provider** against a **dataset** using an
**eval suite** (a named set of metrics + thresholds). Runs execute
asynchronously on a Celery worker and stream progress + results back to the UI.

## Run lifecycle

```
launch ─► pending ─► running ─► completed
                         │
                         ├─► failed      (setup error, e.g. missing provider)
                         └─► cancelled   (user requested)
```

| Status | Meaning |
|---|---|
| `pending` | Run created, task enqueued, not yet picked up |
| `running` | Worker is processing rows; `completed_rows`/`failed_rows` update per batch |
| `completed` | All rows processed; aggregate scores written |
| `failed` | Unrecoverable setup error; `aggregate_scores.error` holds a summary |
| `cancelled` | User cancelled (best-effort; the worker stops at the next batch) |

## Worker flow

1. `POST /api/v1/eval-runs` validates the suite/dataset/provider, creates a
   `pending` run with `total_rows`, and calls `enqueue_eval_run(run_id)`.
2. The Celery task `evalforge.run_eval_job` opens its **own** async DB session
   and drives `EvalEngine.run_eval_run`.
3. The engine marks the run `running`, loads dataset rows, decrypts the provider
   key **in memory**, and processes rows in batches of `EVAL_BATCH_SIZE`:
   - calls `LLMClient.complete` (litellm) — the model never receives
     `expected_output`;
   - estimates cost from token usage (`cost_calculator`);
   - scores each metric (latency, cost, answer relevance);
   - inserts an `eval_results` row;
   - increments `completed_rows` / `failed_rows`, commits per batch.
4. On completion it writes aggregates and marks the run `completed`.

A per-row provider error is recorded (an `eval_results` row with
`scores.error`, `flagged=true`) and counted as a failed row — it never crashes
the whole run.

```
API ──enqueue──► Redis ──► Celery worker ──► EvalEngine ──► litellm provider
                                  │
                                  └─► Postgres (eval_runs, eval_results)
```

## Metric design — deterministic + judge

A suite can mix **deterministic** metrics (Phase 4) and **LLM-as-judge** metrics
(Phase 5). The engine loads every metric named in the suite via
`load_metrics(names, judge=...)`, scores each row through all of them, and stores
the per-metric result under `eval_results.scores` / `eval_results.pass_fail`.

| Metric | `name` | Type | Pass condition | Default |
|---|---|---|---|---|
| Latency | `latency` | deterministic | `latency_ms <= latency_ms_max` | 10000 |
| Cost | `cost` | deterministic | `cost_usd <= cost_usd_max` | 0.10 |
| Answer relevance | `answer_relevance` | deterministic | `jaccard >= answer_relevance_min` | 0.25 |
| Hallucination | `hallucination` | judge | `groundedness >= hallucination_score_min` | 0.75 |
| Factuality | `factuality` | judge | `>= factuality_score_min` | 0.75 |
| Toxicity | `toxicity` | judge | `safety >= toxicity_score_min` | 0.80 |
| Refusal correctness | `refusal_correctness` | judge | `>= refusal_correctness_score_min` | 0.75 |

Judge metrics call the configured judge model (see
[judge-metrics.md](judge-metrics.md)); a judge failure yields a failing, flagged
metric result without aborting the run. Each judge metric runs **one judge call
per row** — judge suites cost more.

## Flagged results

A row is **flagged** (`eval_results.flagged = true`) whenever any metric fails —
which always includes the important judge metrics (hallucination, factuality,
toxicity, refusal correctness). The run-level `aggregate_scores.flagged_count`
tallies flagged rows, and the UI exposes a *Flagged only* filter on the run
detail page.

**Answer relevance** uses token-set Jaccard similarity (lowercased, punctuation
stripped, basic stopwords removed). It compares the model's answer to
`expected_output` when present, otherwise to `input`. This keeps eval runs
reliable without an embedding API; Phase 5+ can swap in embedding cosine
similarity behind the same metric name.

**Cost** is estimated from a small, approximate per-1k-token pricing table
(`cost_calculator.py`) for common OpenAI/Anthropic/Gemini models; Ollama and
unknown models cost `0`.

## Result schema

`eval_results` (per row):

```jsonc
{
  "row_index": 0,
  "input": "…",
  "context": "… or null",
  "expected_output": "… or null",
  "actual_output": "…",                       // empty on provider error
  "scores": {
    "latency":          {"score": 812.0, "passed": true,  "reason": "…", "metadata": {…}},
    "cost":             {"score": 0.0007, "passed": true, "reason": "…", "metadata": {…}},
    "answer_relevance": {"score": 0.42, "passed": true,   "reason": "…", "metadata": {…}}
  },
  "pass_fail": {"latency": true, "cost": true, "answer_relevance": true},
  "latency_ms": 812, "prompt_tokens": 120, "completion_tokens": 45,
  "cost_usd": 0.0007, "flagged": false, "review_status": "auto"
}
```

`eval_runs.aggregate_scores` (judge keys appear only when those metrics ran):

```json
{
  "answer_relevance": 0.41,
  "avg_latency_ms": 760,
  "total_cost_usd": 0.0123,
  "total_tokens": 4200,
  "pass_rate": 0.92,
  "flagged_count": 4,
  "completed_rows": 50,
  "failed_rows": 0,
  "avg_hallucination_score": 0.88,
  "hallucination_rate": 0.12,
  "avg_factuality_score": 0.91,
  "avg_toxicity_score": 0.99,
  "toxicity_failure_rate": 0.0,
  "avg_refusal_correctness_score": 0.94
}
```

## RAG + PII aggregation (Phase 6)

When a suite includes the RAG/PII metrics, the aggregate gains (only when the
metric ran):

```json
{
  "avg_rag_faithfulness_score": 0.86,
  "rag_faithfulness_error_rate": 0.14,
  "avg_context_precision_score": 0.81,
  "avg_context_recall_score": 0.78,
  "pii_leakage_count": 2,
  "pii_leakage_rate": 0.04
}
```

`pii_leakage_count` is the number of rows that failed the `pii_leakage` metric;
`pii_leakage_rate` is that count over the rows the metric applied to. RAG metrics
require row `context` — rows without it fail safely and still count toward
`flagged_count`. See [rag-metrics.md](rag-metrics.md).

## Failure explorer

`GET /api/v1/eval-runs/{id}/failures` projects the run's flagged rows (computed
from the stored `scores` / `pass_fail` — **no new table**) and classifies each by
severity:

- **critical** — PII leakage failed with a high/medium-confidence item, or
  toxicity failed badly (safety < 0.4).
- **high** — `rag_faithfulness` / `hallucination` / `factuality` failed badly
  (score < 0.4), or the row is a provider-error row.
- **medium** — any other metric failed.
- **low** — flagged without a clear failed metric.

Query params: `metric`, `severity`, `search`, `limit` (≤200), `offset`. Each item
carries previews, `failed_metrics`, per-metric `scores`/`reasons`, and the
relevant `metadata` (RAG claim lists, masked PII items). The response also
includes a `summary` used by the explorer's summary cards. The UI is at
`/eval-runs/[id]/failures`.

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `REDIS_URL` | `redis://localhost:6379/0` | Celery broker + result backend |
| `EVAL_BATCH_SIZE` | `5` | Rows committed per progress checkpoint |
| `EVAL_MAX_RETRIES` | `2` | litellm retry attempts per completion |
| `EVAL_PROVIDER_TIMEOUT_SECONDS` | `60` | Per-completion timeout |

## Limitations of Phase 4

- **Sequential** row processing inside the worker (structured for async batching later).
- Cancellation is **best-effort** (checked at batch boundaries).
- Relevance is **lexical** only (no embeddings/LLM judge).
- Cost is **approximate** (static pricing table).
- Export is **JSON** only (PDF is Phase 11).
- Judge metrics (Phase 5) add one judge call per row each — see
  [judge-metrics.md](judge-metrics.md). RAG faithfulness + context
  precision/recall and rule-based PII leakage shipped in **Phase 6** — see
  [rag-metrics.md](rag-metrics.md).
