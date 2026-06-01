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

## Metric design (Phase 4)

All three metrics are deterministic and run offline (no judge model yet):

| Metric | `name` | Pass condition (from `metric_config`) | Default |
|---|---|---|---|
| Latency | `latency` | `latency_ms <= latency_ms_max` | 10000 |
| Cost | `cost` | `cost_usd <= cost_usd_max` | 0.10 |
| Answer relevance | `answer_relevance` | `jaccard >= answer_relevance_min` | 0.25 |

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

`eval_runs.aggregate_scores`:

```json
{
  "answer_relevance": 0.41,
  "avg_latency_ms": 760,
  "total_cost_usd": 0.0123,
  "total_tokens": 4200,
  "pass_rate": 0.92,
  "completed_rows": 50,
  "failed_rows": 0
}
```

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
- LLM-as-judge metrics (hallucination, factuality, toxicity) arrive in **Phase 5**;
  RAG faithfulness in **Phase 6**.
