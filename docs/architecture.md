# EvalForge AI — Architecture

EvalForge is a full-stack platform for evaluating, benchmarking, and red-teaming
LLM applications. This document describes the system as it is being built; items
marked _(future)_ are scaffolded in Phase 1 but implemented in later phases.

## High-level diagram

```
            ┌────────────────┐         ┌──────────────────────────────┐
            │   Next.js UI   │ ─REST─► │        FastAPI backend        │
            │  (dashboard)   │  JSON   │  routers · services · models  │
            └────────────────┘         └───────────────┬──────────────┘
            ┌────────────────┐                          │
            │  CLI (Typer)   │ ─REST─►                  │
            └────────────────┘                          │
                                          ┌─────────────┼───────────────┐
                                          ▼             ▼               ▼
                                   ┌────────────┐ ┌───────────┐ ┌──────────────┐
                                   │ PostgreSQL │ │   Redis   │ │ Celery worker│
                                   │  (schema)  │ │  (queue)  │ │   (future)   │
                                   └────────────┘ └───────────┘ └──────────────┘
                                          │
                            ┌─────────────┴──────────────┐
                            │  LLM provider adapters       │  (future, via litellm)
                            │  OpenAI · Anthropic · Gemini │
                            │  Ollama · custom endpoint    │
                            └──────────────────────────────┘
```

## Components

### Frontend (Next.js 15 + TypeScript)
App Router app styled with Tailwind CSS and shadcn-style primitives. Phase 1
delivers the landing page, the responsive dashboard shell (sidebar + top nav),
the dashboard with placeholder KPI cards and a Recharts risk chart, and polished
empty states for every section. A thin API client (`lib/api.ts`) reads
`NEXT_PUBLIC_API_URL` and currently calls the health endpoint.

### Backend (FastAPI, Python 3.11)
- **App factory** (`app/main.py`) — CORS, structured error handlers, `/api/v1`
  router mounting, lifespan logging.
- **Config** (`app/config.py`) — `pydantic-settings`, environment-driven.
- **Errors** (`app/errors.py`) — every failure renders as
  `{"error": {"code", "message", "details"}}`.
- **Logging** (`app/logging_config.py`) — one-line JSON logs.
- **Routers** — health (live) plus placeholder list endpoints for providers,
  datasets, eval-suites, eval-runs, redteam, reports.
- **Services** — `llm_client`, `eval_engine`, and `redteam_engine` (all
  implemented), plus the judge subsystem and metric/attack libraries.

### Dataset management _(Phase 3 — implemented)_
`routers/datasets.py` provides upload, validate, list, detail, paginated rows,
metadata update, versioning, and delete. Uploaded JSONL/CSV files are parsed and
validated by `services/dataset_parser.py` (required `input`, valid JSON/CSV,
empty-file and 5,000-row limits as errors; duplicate ids and very long inputs as
warnings; unsupported columns preserved under `metadata.extra_fields`). The
original file is persisted via `services/storage.py` (local filesystem under
`STORAGE_DIR`, path-traversal guarded, S3/Supabase-swappable) and parsed rows are
written to `dataset_rows`. Versioning forks a dataset into an immutable snapshot
(`parent_id`, `version + 1`, rows + file copied).

**Dataset flow:** `upload → validate → store file → insert rows → preview/version`.

### LLM-as-judge subsystem _(Phase 5 — implemented)_
`app/services/judge/` provides a judge model abstraction (`LLMJudge`) configured
independently of the evaluated provider (`JUDGE_*` env vars). Judge metrics
(`hallucination`, `factuality`, `toxicity`, `refusal_correctness`) extend the
Phase 4 `Metric` base and are mixable with deterministic metrics in a suite.
G-Eval-style prompts ask the judge for strict JSON (`score` 1-5 + `reason`); a
robust parser tolerates fences/stray text; failures fall back safely (flagged
result, sanitized error) without aborting the run. See
[judge-metrics.md](judge-metrics.md).

### Database (PostgreSQL 15)
Accessed through **async SQLAlchemy 2.0** (`asyncpg`). The full 13-table schema
(organizations, users, provider_configs, datasets, dataset_rows, eval_suites,
eval_runs, eval_results, redteam_attacks, redteam_runs, redteam_results,
baselines, ci_gates) is defined as ORM models and shipped as an initial Alembic
migration. UUID primary keys use Postgres `gen_random_uuid()`; every row carries
a `created_at` timestamp.

### Redis _(queue, wired up later)_
Declared in Docker Compose and config now. In Phase 4 it becomes the Celery
broker and result backend for asynchronous eval/red-team jobs.

### Celery worker _(Phase 4 — implemented)_
A `worker` service (`app/workers/`) consumes jobs from Redis. The Celery task
`evalforge.run_eval_job` is a thin sync wrapper that opens its **own** async DB
session and drives `EvalEngine.run_eval_run`. The API never runs the engine
in-process — it only enqueues via `enqueue_eval_run` (mocked in tests).

**Eval run flow:**
1. `POST /api/v1/eval-runs` validates suite/dataset/provider, creates a
   `pending` run, and enqueues the task.
2. The worker marks the run `running`, decrypts the provider key in memory, and
   processes dataset rows in batches of `EVAL_BATCH_SIZE`: `LLMClient.complete`
   (litellm) → cost estimate → metric scoring (latency, cost, answer relevance)
   → insert `eval_results`, committing progress per batch.
3. On completion it writes `aggregate_scores` and marks the run `completed`. A
   per-row provider error is recorded as a failed row without crashing the run.
4. The UI polls `GET /api/v1/eval-runs/{id}` (and `/results`) every few seconds
   while the run is active. See [eval-engine.md](eval-engine.md).

### Red-team engine _(Phase 7 — implemented)_
The same Celery worker runs `evalforge.run_redteam_job`, which drives
`RedTeamEngine.run_redteam_run`. It reuses `LLMClient` (model under test) and
`LLMJudge.judge_redteam` (server-side vulnerability rubric).

**Red-team run flow:**
1. `POST /api/v1/redteam/runs` validates the provider, resolves the selected
   attacks, applies **severity gating** (high/critical require opt-in + server
   flags), creates a `pending` run with `attack_ids`, and enqueues the task.
2. The worker marks the run `running` and, for each attack, sends the benign
   payload to the provider, judges the response (`is_vulnerable`,
   `vulnerability_score` 0-100, evidence, recommended fix), and stores a
   `redteam_results` row — checkpointing progress into `results_summary`.
3. On completion it computes a severity-weighted `risk_score`, a category/severity
   breakdown, and a heatmap source, then marks the run `completed`. One attack
   failure never crashes the run; provider/judge errors are sanitized.
4. The UI polls status/results/heatmap while active. See
   [redteam-module.md](redteam-module.md) and [redteam-safety.md](redteam-safety.md).

### Analytics service _(Phase 8 — implemented)_
`services/analytics.py` + `routers/analytics.py` power the dashboard, leaderboard,
trends, and run comparison. It is **read-only** and aggregates from the existing
`eval_runs.aggregate_scores` / `redteam_runs.results_summary` JSON (no new
tables): counts and quality/safety/ops averages for the overview; a
provider/model leaderboard ranked by a transparent **composite score** (0.65 eval
quality + 0.20 red-team safety + 0.15 ops, with missing components renormalized);
per-day metric/cost-latency/risk trends; and eval/red-team run comparisons with
per-metric deltas and a "better run" verdict. At demo scale it loads an org's runs
and aggregates in Python; secrets and raw PII are never surfaced. See
[analytics.md](analytics.md).

### Baselines, CI gates & CLI _(Phase 9 — implemented)_
Regression gates build on the existing `baselines` / `ci_gates` tables. A
**baseline** (`services/baselines.py`) pins a completed eval run's scores as a
self-contained snapshot (`baselines.pinned_scores`). A **CI gate**
(`services/ci_gates.py`) evaluates a completed run against a flat `thresholds`
map (`*_min`/`*_max`, with absent metrics skipped) and, when `fail_on_regression`
+ a `baseline_id` are set, against per-metric regression checks. The result
(`CIGateCheckResponse`) carries per-threshold detail, severity-ranked violations,
regression results, and a summary — only aggregate metrics, never secrets/PII.
Both expose routers under `/api/v1/baselines` and `/api/v1/ci-gates`; a shared
`services/run_metrics.py` is the single source of truth for metric extraction +
direction rules.

The **CLI** (`cli/evalforge/`, Typer + httpx + rich) talks only to the API. Its
`gate check` exits `0` (pass) / `1` (fail) / `2` (error), so CI can block a PR; a
GitHub Actions template (`.github/workflows/llm-eval-gate.yml`) installs the CLI,
runs the check, renders a PR scorecard (`evalforge report pr-comment`), and
uploads artifacts. See [ci-gates.md](ci-gates.md) and [cli.md](cli.md).

### LLM provider adapters _(Phase 2 — implemented)_
`services/llm_client.py` wraps [`litellm`](https://github.com/BerriAI/litellm) so a
single interface speaks to OpenAI, Anthropic, Gemini, Ollama, and
OpenAI-compatible custom endpoints. `LLMClient.test_provider_connection` sends a
minimal completion (with a short timeout and bounded retries) to verify a
connection and returns latency + token usage. The actual litellm call is
isolated in a module-level `_acompletion` wrapper so tests mock it without any
network access. The batched-completion path for eval runs is added in Phase 4.

**Provider config + key encryption.** Provider connections live in
`provider_configs`. API keys are encrypted with **AES-256-GCM**
(`services/encryption.py`) before storage and decrypted only in memory when a
connection is tested or used. Responses expose only a masked hint; raw keys are
never returned or logged, and connection-test errors are sanitized. The
`/api/v1/providers` router implements full CRUD plus a `/test` endpoint.

**Provider test flow.**
1. UI/CLI `POST /api/v1/providers/{id}/test`.
2. Router loads the config, decrypts the key in memory.
3. `LLMClient` builds the litellm model string, calls the provider, and returns a
   sanitized `ProviderTestResult` (success, latency, tokens, or error).

### CI gates _(future)_
Phase 9 adds baseline pinning, regression detection, a gate-check endpoint, the
`evalforge` CLI, and a GitHub Actions workflow that fails a PR when thresholds
are crossed.

### Synthetic dataset generation
Phase 10 adds `SyntheticDatasetGenerator` (`services/synthetic_generator.py`),
driven by the Celery worker. A `synthetic_generations` row tracks a job; the
generator builds a JSONL-only prompt (`services/synthetic_prompts.py`), calls the
provider through `LLMClient`, then parses → normalizes (`dataset_parser`) →
deduplicates → validates the rows, storing them as JSON for preview/edit. On
**save**, it materializes a `Dataset(is_synthetic=true)` + `dataset_rows` and a
JSONL copy in storage. Only benign examples are generated (safety guardrails are
always in the prompt); provider keys are decrypted in memory only and errors are
sanitized. Endpoints live under `/api/v1/synthetic`.

**Request flow for a synthetic generation**
1. UI/CLI `POST /api/v1/synthetic/generations` → backend creates a `pending`
   record and enqueues a Celery task.
2. Worker builds the prompt, calls the provider, parses/validates/deduplicates
   the JSONL, and stores rows + issues → `completed` (or `failed`).
3. UI polls `GET /api/v1/synthetic/generations/{id}`; the user previews, edits,
   or deletes rows (which revalidate).
4. `POST .../save` creates the synthetic dataset, which then appears in
   `/datasets` and can be used by the eval engine like any other dataset.

### Reports & exports
Phase 11 adds on-demand reports for eval runs, red-team runs, synthetic
generations, CI gates, and the leaderboard. `ReportDataCollector`
(`services/report_data.py`) builds one structured `report_data` shape from
existing tables/services; pluggable renderers (`services/report_renderers/`)
emit HTML/JSON/CSV/PDF/Markdown bytes; `report_storage` writes them to the local
filesystem (traversal-guarded), and `ReportService` (`services/report_gen.py`)
persists a `report_artifacts` row (metadata + summary + `storage_paths`, never
the bodies). PDF rendering is optional — a missing engine raises
`ReportRenderUnavailable` and is skipped without failing the other formats.
Reports can be shared via a random, unguessable `share_token`. Output never
exposes provider keys, raw filesystem paths, or unmasked PII; HTML is fully
escaped. Endpoints live under `/api/v1/reports` (plus token-gated
`/reports/shared/{token}`).

**Request flow for a report**
1. UI/CLI `POST /api/v1/reports` (or `/preview`) → collect data → render the
   requested formats → save files → persist the artifact.
2. `GET /reports/{id}/download?format=…` streams a stored file.
3. `POST /reports/{id}/share` mints a token; `GET /reports/shared/{token}`
   serves the report publicly (token-gated, shareable-only).

## Request flow for an eval run (target design)
1. UI/CLI `POST /api/v1/eval-runs` → backend creates a run record and enqueues a
   Celery task.
2. Worker loads the dataset, calls the provider via `litellm`, and scores each
   response through the metric pipeline (rule-based + LLM-as-judge).
3. Per-row results and aggregates are written to Postgres.
4. UI polls `GET /api/v1/eval-runs/{id}` for progress; on completion the
   scorecard, heatmap, and traces are available, and CI gates check thresholds.

## Environment configuration
See [`../.env.example`](../.env.example). Key variables: `DATABASE_URL`,
`REDIS_URL`, `BACKEND_CORS_ORIGINS`, `NEXT_PUBLIC_API_URL`, `ENCRYPTION_KEY`,
`JUDGE_MODEL`, `JUDGE_API_KEY`.

### Auth, rate limiting & operations (Phase 12)
Requests resolve a **principal** in `app/deps.py`. In `AUTH_MODE=local` (default)
that's a single default org/user; in `AUTH_MODE=jwt` the `Authorization: Bearer`
token is decoded/verified (`app/auth.py`, stdlib HS256) and its claims map to an
org/user (created on first use). Every domain query is scoped by `org_id`, so
tenants are isolated.

Two middlewares wrap the app (`app/middleware.py`): a **security-headers** layer
(nosniff, frame-deny, referrer, no-store, CSP on `/api/v1`) and an in-memory
**rate limiter** (per-minute default + stricter per-hour budget on expensive
write endpoints → `429` + `Retry-After`). `app/routers/system.py` exposes
`/system/status` and `/system/demo-readiness` for diagnostics; expired reports
are cleaned via `app/services/cleanup.py` (`POST /reports/cleanup-expired` or the
CLI). `app/scripts/seed_demo.py` seeds a full, **offline** demo dataset.
