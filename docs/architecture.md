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
- **Services** — `llm_client`, `eval_engine`, `redteam_engine` interface stubs
  (no network calls in Phase 1).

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

### Celery worker _(future)_
Phase 4 adds a worker service that picks up eval jobs, calls providers in
batched async tasks, scores each row through the metric pipeline, and writes
results back to Postgres.

### LLM provider adapters _(future)_
Phase 2 implements `services/llm_client.py` on top of `litellm` so a single
interface speaks to OpenAI, Anthropic, Gemini, Ollama, and OpenAI-compatible
custom endpoints, with retry/backoff and token accounting.

### CI gates _(future)_
Phase 9 adds baseline pinning, regression detection, a gate-check endpoint, the
`evalforge` CLI, and a GitHub Actions workflow that fails a PR when thresholds
are crossed.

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
