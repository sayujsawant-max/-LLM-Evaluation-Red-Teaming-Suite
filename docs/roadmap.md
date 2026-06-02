# EvalForge AI — Roadmap

EvalForge is delivered in **12 phases**. Phases 1–9 are complete.

| Phase | Title | Definition of Done |
|---|---|---|
| **1 ✅** | **Project scaffolding** | `docker compose up` starts all services; `/api/v1/health` returns 200; one passing CI test; SaaS-style UI shell; full DB schema + migration. |
| **2 ✅** | **Provider integration** | Connect any provider, encrypt key (AES-256-GCM), test connection, manage from the UI (litellm). |
| **3 ✅** | **Dataset management** | Upload/validate JSONL & CSV, preview rows, paginate, update metadata, fork a v2 version, delete. |
| **4 ✅** | **Core eval engine** | Launch an eval run, Celery worker processes rows, latency/cost/relevance scored, live progress, JSON export. |
| **5 ✅** | **LLM-as-judge metrics** | Hallucination, factuality, toxicity, refusal-correctness scored by a judge model with reasoning; mixable suites; flagged rows. |
| **6 ✅** | **RAG-specific metrics** | RAG faithfulness working; PII leakage flags a test dataset; failure explorer + trace viewer complete. |
| **7 ✅** | **Red-teaming module** | 24 built-in benign attacks; risk heatmap renders; severity gating; no harmful payloads in repo. |
| **8 ✅** | **Dashboard & leaderboard** | Leaderboard ranks by composite score; time-series charts populate; run comparison shows deltas. |
| **9 ✅** | **Regression & CI gates** | `evalforge gate check` exits 1 on threshold breach; baselines + regression checks; GitHub Actions template + PR scorecard. |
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

## Phase 5 — what shipped

**Backend**
- Judge subsystem (`app/services/judge/`): `base` (JudgeRequest/JudgeResponse), `prompts` (G-Eval rubrics, strict-JSON), `parser` (fences/stray-text/fallback), `llm_judge` (`LLMJudge`, `_acompletion` seam, safe fallback, sanitized errors).
- Four judge metrics extending `JudgeMetric`: `hallucination`, `factuality`, `toxicity`, `refusal_correctness`; registered alongside the deterministic three.
- `load_metrics(names, judge=...)` injects a shared judge; `EvalEngine` runs mixed metrics, isolates per-metric failures, flags rows, and emits judge aggregates (avg_hallucination_score, hallucination_rate, avg_factuality_score, avg_toxicity_score, toxicity_failure_rate, avg_refusal_correctness_score, flagged_count).
- `JUDGE_PROVIDER/MODEL/API_KEY/ENDPOINT_URL/TEMPERATURE/TIMEOUT_SECONDS/MAX_RETRIES` config; `Core Judge Suite` defaults.
- 19 new tests (parser, llm_judge, judge metrics, engine) — 92 total green, all judge calls mocked.

**Frontend**
- `/eval-suites`: grouped metric picker (basic vs judge) with per-metric thresholds; **Core Relevance** + **Core Judge** quick-creates; judge metric badges.
- `/eval-runs/[id]`: dynamic score summary (judge cards appear only when present); results table shows judge badges + clear flagged badge; trace viewer shows judge reasons + metadata (hallucination_rate, toxicity_risk, confidence, inferred/expected behavior).
- `/eval-runs` cards surface flagged count + hallucination rate. Types: METRIC_CATALOG, judge aggregate fields.

**Docs/fixtures**
- New `docs/judge-metrics.md`; README + metrics + eval-engine updates; benign `fixtures/datasets/judge_metrics_demo.jsonl`.

## Phase 6 — what shipped

**Backend**
- Three RAG judge metrics extending `JudgeMetric`: `rag_faithfulness`, `context_precision`, `context_recall` (strict-JSON evidence lists; fail safely without a judge call when `context` is missing).
- Rule-based `pii_leakage` metric (regex for email/phone/credit_card/ssn/aadhaar/pan/ip/api_key + optional spaCy NER); fully offline, **masked** values only — raw secrets never stored.
- All four registered in `METRIC_REGISTRY`/`SUPPORTED_METRICS`/`IMPORTANT_METRICS`; `EvalEngine` emits RAG/PII aggregates (avg_rag_faithfulness_score, rag_faithfulness_error_rate, avg_context_precision_score, avg_context_recall_score, pii_leakage_count, pii_leakage_rate).
- `RAG Evaluation Suite` defaults; failure explorer endpoint `GET /eval-runs/{id}/failures` with severity classification (critical/high/medium/low), metric/severity/search filters, and a summary (`app/services/failure_explorer.py`).
- 25 new tests (RAG prompts/metrics, PII detection+masking, engine RAG/PII, failures API + severity) — all green, judge calls mocked, no model downloads.

**Frontend**
- `/eval-suites`: new **RAG & safety** metric group + **RAG Evaluation Suite** quick-create; RAG badges.
- `/eval-runs/[id]`: RAG/PII scorecards; **Failure Explorer** button when `flagged_count > 0`; results-table trace shows supported/unsupported claims, relevant/irrelevant + covered/missing context points, masked PII items, and RAG fail / PII fail / critical badges.
- New `/eval-runs/[id]/failures` route with summary cards, metric/severity/search filters, expandable failure cards. Components: `failure-explorer`, `failure-card`, `failure-severity-badge`, `failure-filter-bar`. API `getEvalRunFailures`; types `EvalFailure`, `EvalFailuresResponse`, `FailureSeverity`, `PiiDetectedItem`.

**Docs/fixtures**
- New `docs/rag-metrics.md`; README + metrics + eval-engine + roadmap updates; synthetic `fixtures/datasets/rag_eval_demo.jsonl` (18 rows; fake PII only).

## Phase 7 — what shipped

**Backend**
- Built-in attack library (`app/services/redteam_attack_library.py`): 24 **benign** attacks across 12 categories; `get_builtin_attacks`, idempotent `seed_builtin_attacks`, and `validate_attack_payload_safety` (rejects genuinely harmful custom payloads).
- `redteam_vulnerability` judge prompt + `LLMJudge.judge_redteam` (strict JSON: is_vulnerable / vulnerability_score 0-100 / evidence / recommended_fix; safe fallback on error).
- `RedTeamEngine` (`app/services/redteam_engine.py`): per-attack execute → judge → store `redteam_results`; severity-weighted `risk_score`, category/severity breakdown, heatmap source; per-attack error isolation; best-effort cancel.
- Celery `run_redteam_job` + `enqueue_redteam_run`. Full router (`app/routers/redteam.py`): attacks list/create/update/delete/seed, run launch/list/status/results/heatmap/cancel/export — with **severity gating** (`REDTEAM_ENABLE_HIGH`/`REDTEAM_ENABLE_CRITICAL`/`REDTEAM_MAX_ATTACKS_PER_RUN`).
- Model: added `redteam_attacks.expected_behavior` (Alembic `0002`); portable `attack_ids` for SQLite tests; progress + structured judge output stored without new columns (`results_summary` / JSON-packed `judge_reasoning`).
- 28 new tests (library, engine, judge parsing, API + gating) — 150 total green, provider/judge mocked, no network, no model downloads.

**Frontend**
- Real `/redteam`: safety notice, summary cards, seed + launch actions, Runs/Attack-Library tabs.
- `/redteam/[id]`: risk-score card + level, summary cards, **risk heatmap**, category breakdown, results table with category/severity/vulnerable/search filters, expandable vulnerable traces (evidence + recommended fix), export JSON, cancel, 3s polling.
- Components: `redteam-run-launch-dialog`, `redteam-run-card`, `redteam-risk-score-card`, `redteam-attack-card`, `redteam-attack-library`, `redteam-safety-notice`, `redteam-status-badge`, `redteam-heatmap`, `redteam-results-table`, `redteam-result-trace` (+ shared `redteam-style`). API client + types.

**Docs/fixtures/env**
- New `docs/redteam-module.md`; expanded `redteam-safety.md`; README + architecture + roadmap updates; `fixtures/redteam/builtin_attacks.jsonl` (exported from the library) + `WARNING.md`; `.env.example` red-team flags.

## Phase 8 — what shipped

**Backend**
- `app/services/analytics.py` (`AnalyticsService`) + `app/routers/analytics.py`: read-only aggregation from existing `eval_runs.aggregate_scores` / `redteam_runs.results_summary` (no new tables).
- Endpoints: `/analytics/overview`, `/leaderboard`, `/trends`, `/cost-latency`, `/risk-trend`, `/compare/eval-runs`, `/compare/redteam-runs`.
- Transparent **composite score** (0.65 eval quality + 0.20 red-team safety + 0.15 ops; missing components renormalized) ranks the leaderboard. Per-day trend grouping; eval/red-team run comparison with per-metric deltas + direction + better-run verdict.
- 15 new tests (overview, leaderboard ranking + partial-data composite, trend grouping, unknown-metric error, comparisons, API) — 165 total green, no provider/judge/Redis.

**Frontend**
- Real analytics `/dashboard` (8 metric cards, pass/hallucination/risk trend charts + cost-latency chart, recent activity, risk summary, top-provider snapshot, quick actions, polished empty state).
- `/leaderboard` (sortable composite-ranked table, provider/min-runs/include-redteam filters, "how score is calculated" panel).
- `/compare` (Eval + Red-Team tabs, run selectors, side-by-side summaries, delta tables, red-team category breakdown). Sidebar gains **Compare**.
- 11 analytics components (`components/analytics/`) + Recharts charts; API client methods + types.

**Docs**
- New `docs/analytics.md`; README + architecture + roadmap updates.

## Phase 9 — what shipped

**Backend**
- Baselines: `services/baselines.py` + `routers/baselines.py` — pin a completed eval run's scores (self-contained `pinned_scores` snapshot), list/get/delete, and compare a run to a baseline with per-metric deltas + regression flags.
- CI gates: `services/ci_gates.py` + `routers/ci_gates.py` — CRUD plus `check` (threshold map `*_min`/`*_max` with absent metrics skipped, severity-ranked violations) and baseline regression checks (generic `regression_delta_max` + dedicated drop/increase keys). `CIGateCheckResponse` carries threshold results, violations, regressions, and a summary — aggregate metrics only.
- Shared `services/run_metrics.py` (extraction + direction rules). Migration `0003` adds `ci_gates.name`/`description`. 18 new tests — 183 total green, offline.

**CLI** (`cli/evalforge/`, Typer + httpx + rich)
- `config set/show` (masked key), `run status/wait/export`, `baseline list/create/compare`, `gate list/check` (`--json`), `report pr-comment`. `gate check` exits 0/1/2. `pip install -e ./cli` → `evalforge`. 10 CLI tests (HTTP mocked).

**GitHub Actions**
- `.github/workflows/llm-eval-gate.yml` template: installs CLI, runs `gate check --json` (fails job on gate failure), renders a PR scorecard, uploads artifacts; `workflow_dispatch` inputs `run_id`/`gate_id`.

**Frontend**
- Real `/ci-gates` (Gates / Baselines / Gate Check tabs): create/edit/delete gates with a grouped threshold editor + baseline selector; pin/delete baselines + compare-to-baseline; run a gate check and see pass/fail, violations, regressions, and a copyable CLI command. 9 components in `components/ci-gates/`; API client + types.

**Docs**
- New `docs/ci-gates.md` + `docs/cli.md`; README + architecture + roadmap updates.

## Phase 10 — what shipped

**Backend**
- `app/schemas/synthetic.py` (generation create/response/preview/save schemas + the 11 supported dataset types) and `app/models/entities.py::SyntheticGeneration` (history row; rows/issues/config in JSON until saved). Migration `0004_synthetic_generations`.
- `app/services/synthetic_prompts.py`: `build_synthetic_dataset_prompt`, `get_dataset_type_instructions`, `get_safety_guardrails` — JSONL-only contract, per-type requirements, difficulty distribution, unanswerable rows, and always-on safety guardrails.
- `app/services/synthetic_generator.py` (`SyntheticDatasetGenerator`): build prompt → `LLMClient.complete` → robust JSONL parse (fences/prose/bad lines) → `dataset_parser.normalize_dataset_row` → dedupe (exact + near-duplicate input) → per-row quality validation → store. `save_generation_as_dataset` creates a `Dataset(is_synthetic=true)` + `dataset_rows` + a JSONL copy in storage. Provider keys decrypted in memory only; errors sanitized; fails on provider error / zero parsed / zero valid.
- `app/workers/eval_tasks.py`: `run_synthetic_generation_job` + `enqueue_synthetic_generation`.
- `app/routers/synthetic.py` under `/api/v1/synthetic`: list/create/get generations, preview, edit rows (PUT), delete row, save, cancel, delete. Registered in `main.py`.
- 38 new tests (prompt builder, parser, dedup, generation service with mocked LLM, save/cancel/edit, API) — **221 backend + 10 CLI green**, no real LLM calls, no Redis. ruff + black clean.

**Frontend**
- `/synthetic` (generator form + history) and `/synthetic/[id]` (status, progress, counts, validation panel, preview/edit table, save dialog) with auto-poll while pending/running. 9 components in `components/synthetic/`. Sidebar gains **Synthetic**. API client methods + types.

**Docs/fixtures/env**
- New `docs/synthetic-generation.md`; README + architecture + roadmap updates; `fixtures/datasets/synthetic_generation_seed_examples.jsonl` (safe rag_qa/refusal_eval/finance_qa/customer_support_qa seeds); `.env.example` `SYNTHETIC_*` settings.

## Phase 11 — what shipped

**Backend**
- `app/schemas/reports.py` (`ReportType`/`ReportFormat` enums + create/preview/generate/share/shared schemas) and `app/models/entities.py::ReportArtifact` (metadata + summary + `storage_paths` + random `share_token`; bodies never in DB). Migration `0005_report_artifacts`.
- `app/services/report_data.py` (`ReportDataCollector`): one structured `report_data` shape (summary/meta/sections/csv) for eval runs, red-team runs, synthetic generations, CI gates (reusing `CIGateService`), and the leaderboard (reusing `AnalyticsService`). No secrets / no PII un-masking.
- `app/services/report_renderers/` — `json` (safe UUID/datetime/Decimal), `csv` (one row per result/provider/violation; valid when empty), `html` (standalone, inline CSS, no scripts, fully escaped), `pdf` (ReportLab behind `ReportRenderUnavailable`), `markdown` (PR scorecard / summary). `base` holds the exception + content-type maps.
- `app/services/report_storage.py` (traversal-guarded local FS under `reports/`, `secrets.token_urlsafe` share tokens) and `app/services/report_gen.py` (`ReportService`): preview/generate/list/get/delete/download/share/shared. A single failing format is recorded in `summary.errors` and never blocks the rest; all-fail → 400.
- `app/routers/reports.py` replaces the placeholder: list/preview/generate/get/delete/download/share + token-gated `shared/{token}` (+ download), declared before `/{report_id}`. Existing eval/red-team JSON export endpoints untouched.
- `reportlab` added to requirements; conftest `_TEST_TABLES` + models export include `ReportArtifact`. 32 new tests (renderers, collector, service, API) — **253 backend green**, no real PDF engine dependence (PDF path both real-rendered and mock-unavailable), no Redis/LLM/network. ruff + black clean.

**CLI**
- `evalforge report generate` (`--type/--source-id/--run-id/--formats/--title/--shareable/--include-raw/--failures-only`) and `report download` (`--report-id/--format/--output`); `report pr-comment` unchanged. Exit 0 success / 2 error; never prints secrets. 3 new CLI tests — **13 CLI green**.

**Frontend**
- Real `/reports` (generate dialog with preview, type/search filters, report cards), `/reports/[id]` (summary cards, downloads, sandboxed HTML preview iframe, share), and public `/reports/shared/[token]`. 8 components in `components/reports/`. API client methods + types. lint + tsc + build + prettier green.

**Docs**
- New `docs/reports.md`; README + architecture + roadmap updates.

## Phase 12 — what shipped

**Backend**
- Auth foundation `app/auth.py`: `AUTH_MODE=local|jwt`, stdlib HS256 JWT encode/decode + signature verification (`SUPABASE_JWT_SECRET`), `Principal` from claims (`org_slug`/`email`), `resolve_principal`. `app/deps.py` rewritten auth-aware: `get_current_org`/`get_current_user`/`get_current_org_id`/`get_current_user_id`, get-or-create org+user; `get_default_org` kept as an alias so every existing router is unchanged and local mode stays frictionless.
- `app/middleware.py`: security headers (nosniff, X-Frame-Options DENY, Referrer-Policy, Cache-Control no-store, CSP on `/api/v1`) + in-memory fixed-window rate limiting (per-minute default + per-hour for expensive POSTs: eval-runs/redteam-runs/synthetic/reports/provider-test) returning 429 + Retry-After; both wired in `main.py`.
- `app/services/cleanup.py` `cleanup_expired_reports` + `POST /reports/cleanup-expired` (org-scoped) + `evalforge report cleanup-expired`.
- `app/routers/system.py`: `GET /system/status` (version/auth/db/redis/storage/reportlab/celery + module map) and `/system/demo-readiness` (checklist + warnings + counts).
- `app/scripts/seed_demo.py`: idempotent, **offline** demo seeding (providers w/ no keys, fixtures→datasets, suites, fabricated eval runs+results, built-in attacks + a completed red-team run, baseline, CI gate, one shareable report); `--reset`. Config: `AUTH_MODE/REQUIRE_AUTH/SUPABASE_*/DEFAULT_*/RATE_LIMIT_*/FRONTEND_URL`. conftest adds `users` table + disables rate limiting (one test re-enables). 13 new tests — **266 backend green**, ruff+black clean, offline.

**CLI**
- `evalforge doctor` (calls `/system/status`), `evalforge demo seed|readiness`, `evalforge report cleanup-expired`. 3 new tests — **16 CLI green**.

**Frontend**
- `/settings` rebuilt as a live system-status + demo-readiness + modules + docs page; sidebar footer version/mode marker; api client + types. lint + tsc + build + prettier green.

**Docker / docs / GitHub**
- `docker-compose.prod.example.yml` (baked images, one-shot migrate, persistent `report_storage` volume); backend `.dockerignore` excludes `storage`; both compose files validate. New `docs/deployment.md`, `docs/environment.md`, `docs/security.md`, `docs/demo-script.md`, `docs/screenshots-checklist.md`. New `CONTRIBUTING.md`, `SECURITY.md`, `.github/ISSUE_TEMPLATE/*`, `.github/pull_request_template.md`. README polished to portfolio-ready. **All 12 phases complete.**

**Known issues:** two transitive npm advisories in the Next.js toolchain remain (fix requires a breaking Next major upgrade — deferred); rate limiter is per-process in-memory; report expiry cleanup is manual; jwt mode is a verified foundation (no live IdP wired).
