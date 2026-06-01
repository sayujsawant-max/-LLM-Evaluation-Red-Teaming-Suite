# EvalForge AI — Roadmap

EvalForge is delivered in **12 phases**. Phase 1 (foundation) is complete.

| Phase | Title | Definition of Done |
|---|---|---|
| **1 ✅** | **Project scaffolding** | `docker compose up` starts all services; `/api/v1/health` returns 200; one passing CI test; SaaS-style UI shell; full DB schema + migration. |
| **2 ✅** | **Provider integration** | Connect any provider, encrypt key (AES-256-GCM), test connection, manage from the UI (litellm). |
| **3 ✅** | **Dataset management** | Upload/validate JSONL & CSV, preview rows, paginate, update metadata, fork a v2 version, delete. |
| **4 ✅** | **Core eval engine** | Launch an eval run, Celery worker processes rows, latency/cost/relevance scored, live progress, JSON export. |
| 5 | LLM-as-judge metrics | Hallucination + factuality + toxicity scores with judge reasoning per row. |
| 6 | RAG-specific metrics | RAG faithfulness working; PII leakage flags a test dataset; trace viewer complete. |
| 7 | Red-teaming module | 24 built-in attacks; risk heatmap renders; no harmful payloads in repo. |
| 8 | Dashboard & leaderboard | Leaderboard ranks correctly; time-series charts populate; run comparison shows deltas. |
| 9 | Regression & CI gates | `evalforge gate check` exits 1 on threshold breach; GitHub Actions posts a PR comment. |
| 10 | Synthetic data generation | Generate 50 valid JSONL rows for a domain in <60s. |
| 11 | Reports & exports | Downloadable PDF report with scorecard, failure list, and risk summary. |
| 12 | Polish & production-readiness | Live public URL; README GIFs; demo data seeded; zero broken UI pages. |

## Phase 1 — what shipped

**Backend**
- FastAPI app factory with CORS, structured error envelope, JSON logging.
- Health (`/health`, `/health/ready`, `/version`) endpoints.
- Async SQLAlchemy engine + session dependency.
- All 13 ORM models + initial Alembic migration (`0001_initial`).
- Placeholder routers (providers, datasets, eval-suites, eval-runs, redteam, reports).
- Service interface stubs (no real LLM calls).
- pytest suite (health/version/ready/root/placeholder) — green.
- ruff + black configured and clean.

**Frontend**
- Next.js 15 + TypeScript + Tailwind + shadcn-style primitives + Recharts.
- Landing page with hero "Measure, break, and improve your LLM systems."
- Dashboard shell (sidebar, top nav, responsive layout).
- Dashboard with 6 KPI cards, recent-runs, risk summary chart, performance snapshot.
- Polished empty states for all 9 sections.

**Infra & docs**
- Docker Compose (postgres, redis, backend, frontend).
- `.env.example`, `.gitignore`, MIT `LICENSE`.
- Typer CLI placeholder.
- Demo fixtures (general QA dataset + benign red-team attacks).
- Docs: architecture, roadmap, metrics, redteam-safety.
- GitHub Actions `test.yml` (backend lint/test + frontend lint/build).

## Phase 2 — what shipped

**Backend**
- AES-256-GCM encryption service (`services/encryption.py`) — encrypt/decrypt/mask.
- litellm-backed `LLMClient.test_provider_connection` (OpenAI, Anthropic, Gemini, Ollama, custom).
- Provider CRUD + `/test` router with encrypted key storage; raw keys never returned.
- Provider Pydantic schemas + `ProviderType` enum with validation.
- Default-local-org dependency (no auth yet).
- Portable ORM column types (Uuid + JSON variant) so the suite runs on SQLite.
- 23 new tests (encryption, llm_client, provider CRUD/test) — all mocked, no real API calls.

**Frontend**
- Real `/providers` page: list, add, edit, delete, test, with loading/empty/error/success states.
- Components: `provider-form`, `provider-card`, `provider-test-result`, `provider-empty-state`.
- UI primitives: input, label, select, switch, dialog, alert.
- API client methods: list/create/update/delete/test providers.

**Docs**
- New `docs/providers.md`; README Provider Integration section; architecture + env updates.

## Phase 3 — what shipped

**Backend**
- Dataset parser (`services/dataset_parser.py`): JSONL/CSV parse, validation (errors + warnings), normalization, 20-row preview, extra-fields preservation.
- Local storage service (`services/storage.py`): save/read/delete, path-traversal guarded, S3/Supabase-swappable.
- Dataset router: `upload`, `validate`, `list` (filters), `detail`, paginated `rows` (search + difficulty), metadata `update`, `version` (fork), `delete`.
- Dataset Pydantic schemas; `STORAGE_DIR` + `MAX_DATASET_ROWS` config; `python-multipart` dep.
- Portable `text[]` columns so the suite still runs on SQLite.
- 22 new tests (parser + dataset API) with per-test temp storage — 48 total green.

**Frontend**
- Real `/datasets` page: search/domain/format filters, card grid, loading/empty/error states.
- Multi-step upload dialog (metadata → validate & preview → save) with validation panel + preview table.
- `/datasets/[id]` detail page: metadata summary, paginated rows table, input search + difficulty filter, version + delete.
- Components: upload-dialog, card, preview-table, validation-panel, empty-state, version-dialog; UI `textarea`.
- API client + types for all dataset operations (multipart aware).

**Docs/fixtures**
- New `docs/datasets.md`; README Dataset Management section; architecture update.
- Demo fixtures: `finance_rag_qa_demo.jsonl`, `safety_qa_demo.jsonl`, `general_qa_demo.csv` (benign).

## Phase 4 — what shipped

**Backend**
- Celery app + worker (`app/workers/`), Redis broker; `run_eval_job` task + `enqueue_eval_run` helper.
- `LLMClient.complete` + `LLMCompletionResult` (expected output never sent to the model).
- `cost_calculator.py` (approximate per-1k-token pricing table).
- Metrics package (`base`, `latency`, `cost`, deterministic Jaccard `relevance`) + registry.
- `EvalEngine`: batched row processing → metric scoring → `eval_results` → aggregates; per-row error isolation; best-effort cancel.
- Eval suite CRUD + eval run lifecycle router (launch/list/status/results/result-detail/cancel/JSON-export).
- `EVAL_BATCH_SIZE`/`EVAL_MAX_RETRIES`/`EVAL_PROVIDER_TIMEOUT_SECONDS` config; `worker` service in docker-compose.
- 25 new tests — 73 total green, all mocked (no Redis/LLM).

**Frontend**
- Real `/eval-suites` (list/create/quick-create default/delete) and `/eval-runs` (launch dialog, cards, status filter, auto-refresh).
- `/eval-runs/[id]`: live progress, aggregate summary, paginated results table with expandable traces, search + flagged filter, JSON export, 3s polling.
- Components: launch-dialog, run-card, status-badge, progress, score-summary, results-table; API client + types.

**Docs**
- New `docs/eval-engine.md`; README Core Eval Engine section; architecture + metrics updates.
