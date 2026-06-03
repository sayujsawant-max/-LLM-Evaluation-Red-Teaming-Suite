# EvalForge AI — LLM Evaluation & Red-Teaming Suite

[![Tests](https://github.com/sayujsawant-max/-LLM-Evaluation-Red-Teaming-Suite/actions/workflows/test.yml/badge.svg)](https://github.com/sayujsawant-max/-LLM-Evaluation-Red-Teaming-Suite/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)
![Next.js 15](https://img.shields.io/badge/Next.js-15-black.svg)

> **Measure, break, and improve your LLM systems.**

EvalForge AI is a full-stack, open-source platform for **evaluating, benchmarking, and adversarially testing** large language model applications. Connect any LLM provider, build evaluation suites across 20+ metrics (hallucination, RAG faithfulness, toxicity, PII leakage, jailbreak resistance, and more), run asynchronous batched eval jobs against a red-teaming harness, and surface results as interactive scorecards, risk heatmaps, regression timelines, and CI/CD pass-fail gates.

> ✅ **All 12 build phases are complete.** Project scaffold, database schema, API skeleton, SaaS-style UI shell, Docker Compose, docs, tests; the **provider integration layer** (register/test/manage OpenAI, Anthropic, Gemini, Ollama, custom endpoints with encrypted key storage); **dataset management** (upload/validate/preview/version JSONL & CSV datasets); the **core eval engine** (Celery worker scoring latency, cost, answer relevance); **LLM-as-judge metrics** (hallucination, factuality, toxicity, refusal correctness); **RAG-specific metrics + PII leakage + Failure Explorer** (rag_faithfulness, context_precision, context_recall, rule-based PII detection); the **red-team module** (24 benign built-in attacks, server-side vulnerability judge, risk score, and risk heatmap); the **analytics dashboard, model leaderboard & run comparison** (composite scoring, trend charts, side-by-side deltas); and **regression gates + baselines + a CLI** (`evalforge gate check` with CI exit codes and a GitHub Actions template); **synthetic dataset generation** (LLM-generated, validated, deduplicated golden sets); **reports & exports** (HTML/JSON/CSV/PDF/Markdown + shareable links); and a **production-readiness layer** (local/JWT auth with org isolation, rate limiting, security headers, system diagnostics, offline demo seed, and deployment docs). See the [Roadmap](docs/roadmap.md).

---

## What it does

EvalForge is the **observability layer for production LLM applications**. It lets engineers and teams:

- Connect one or more LLM providers (OpenAI, Anthropic, Gemini, Ollama, or any OpenAI-compatible endpoint).
- Upload or synthetically generate evaluation datasets.
- Define evaluation suites across **20+ metrics**.
- Run **asynchronous, batched** evaluation jobs and red-team attacks.
- Track **regressions** over time and gate CI/CD with configurable thresholds.
- Explore failure cases trace-by-trace with LLM-judge reasoning.

## Features

- ✅ **20+ evaluation metrics** — hallucination, factuality, RAG faithfulness, context precision/recall, toxicity, bias, PII leakage, jailbreak resistance, over-refusal, consistency, latency, cost.
- 🔴 **Red-teaming harness** — 10 attack categories with risk heatmaps and severity gating (benign proxy payloads only).
- ⚡ **Async batched evaluation** — Redis + Celery-ready job architecture.
- 🔌 **Multi-provider** — OpenAI, Anthropic, Gemini, Ollama, and custom endpoints (via `litellm`).
- 📊 **Model leaderboard + regression tracking** — cross-run aggregates and baselines.
- 🦾 **CI/CD integration** — GitHub Actions eval gate with pass/fail thresholds.
- 💻 **CLI** — `evalforge run start`, `evalforge gate check`, and more (Typer).

## Architecture overview

```
Next.js UI  ──REST/JWT──►  FastAPI backend  ──►  Celery workers (eval jobs)
   │                            │                      │
   CLI (Typer)                  ├─ PostgreSQL          └─ Redis queue
                                └─ Object storage
                          LLM provider adapters (litellm):
                          OpenAI · Anthropic · Gemini · Ollama · Custom
```

Full detail in [docs/architecture.md](docs/architecture.md).

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Next.js 15 (App Router) + TypeScript + Tailwind CSS + shadcn/ui + Recharts |
| Backend | FastAPI (Python 3.11), async SQLAlchemy 2.0, Pydantic v2 |
| Database | PostgreSQL 15 |
| Migrations | Alembic |
| Queue | Redis + Celery (async eval worker) |
| CLI | Typer |
| Local dev | Docker Compose |
| Tooling | ruff + black (Python), ESLint + Prettier (TS), pytest |

---

## Quick start (Docker Compose)

```bash
cp .env.example .env          # set ENCRYPTION_KEY at minimum
docker compose up --build
docker compose exec backend alembic upgrade head            # create tables
docker compose exec backend python -m app.scripts.seed_demo # offline demo data
```

Then open:
- Frontend → http://localhost:3000
- API docs → http://localhost:8000/docs
- Health   → http://localhost:8000/api/v1/health
- System   → http://localhost:8000/api/v1/system/status

> 🌱 **Demo data** is seeded with **no LLM calls** — providers (no keys), datasets, fabricated eval + red-team runs, a baseline, a CI gate, and a shareable report. Re-runnable; add `--reset` to clear first.

## Local setup (without Docker)

### Backend

```bash
cd backend
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Point DATABASE_URL at a running Postgres (see .env.example)
export DATABASE_URL=postgresql+asyncpg://evalforge:evalforge@localhost:5432/evalforge

# Apply migrations
alembic upgrade head

# Run the API
uvicorn app.main:app --reload --port 8000
```

### Backend commands

```bash
uvicorn app.main:app --reload     # run dev server
pytest                            # run tests
ruff check .                      # lint
black .                           # format
alembic revision --autogenerate -m "msg"   # new migration
alembic upgrade head              # apply migrations
```

### Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
```

### Frontend commands

```bash
npm run dev        # dev server
npm run build      # production build
npm run lint       # ESLint
npm run format     # Prettier
```

---

## Provider Integration

EvalForge connects to LLM providers through a single [`litellm`](https://github.com/BerriAI/litellm) abstraction. Full detail in [docs/providers.md](docs/providers.md).

**Supported providers:** OpenAI, Anthropic, Google Gemini, Ollama (local), and any custom OpenAI-compatible endpoint.

**How API keys are stored:** keys are encrypted at rest with **AES-256-GCM** before they reach the database. API responses only ever expose a masked hint (`sk-p...wxyz`) — the raw key is never returned and never logged. Keys are decrypted in memory only when a connection is tested or used.

**Required environment variable:** `ENCRYPTION_KEY` must be a base64-encoded 32-byte value. Generate one with:

```bash
python -c "import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

**Testing a connection:** from the Providers page click **Test**, or call the API:

```bash
curl -X POST http://localhost:8000/api/v1/providers/{id}/test -d '{}'
```

The backend decrypts the key in memory, sends a minimal completion via litellm, and returns latency + token usage (or a sanitized error).

**Local Ollama:** run Ollama (`ollama pull llama3`), then add a provider with `provider = ollama`, `model = llama3`, `endpoint_url = http://localhost:11434` and no API key.

## Dataset Management

Upload **JSONL** or **CSV** evaluation datasets, validate and preview them before saving, then store immutable versions. Full detail in [docs/datasets.md](docs/datasets.md).

**Standard row fields:** `input` (required), `context`, `expected_output`, `metadata`, plus `domain` / `difficulty` / `tags`.

**JSONL:**
```jsonl
{"id": "q001", "input": "What was Apple's revenue in Q3 2023?", "context": "Apple reported revenue of $81.8 billion...", "expected_output": "Apple's revenue in Q3 2023 was $81.8 billion.", "metadata": {"domain": "finance", "difficulty": "easy", "tags": ["earnings", "rag-qa"]}}
```

**CSV:**
```csv
id,input,context,expected_output,domain,difficulty,tags
q001,"What is the capital of France?","France...","Paris","general","easy","geography"
```

**Validation rules:** `input` is required and non-empty; JSONL lines must be valid JSON objects; CSV must include an `input` column; empty files and datasets over 5,000 rows are rejected; duplicate ids and very long inputs are warnings. The `/datasets/validate` endpoint previews the first 20 rows without saving.

**Upload flow:** choose file → validate & preview → save. The original file is stored locally (`backend/storage/`, git-ignored); the abstraction swaps cleanly for Supabase/S3 later. Demo datasets live in [`fixtures/datasets/`](fixtures/datasets/).

## Core Eval Engine

Benchmark a provider against a dataset using an eval suite. Runs execute asynchronously on a **Celery worker** (Redis broker) and score three deterministic metrics — **latency**, **cost**, and **answer relevance** (lexical Jaccard, no embedding API required). Full detail in [docs/eval-engine.md](docs/eval-engine.md).

**Run the worker** (separate process from the API):

```bash
cd backend
celery -A app.workers.celery_app:celery_app worker --loglevel=info
# or just: docker compose up   (starts postgres, redis, backend, worker, frontend)
```

**Example workflow:**
1. **Add a provider** (`/providers`) — e.g. OpenAI `gpt-4o` with your key.
2. **Upload a dataset** (`/datasets`) — e.g. `fixtures/datasets/finance_rag_qa_demo.jsonl`.
3. **Create a suite** (`/eval-suites`) — click *Quick-create Core Relevance Suite*.
4. **Launch an eval run** (`/eval-runs`) — pick the provider, dataset, and suite.
5. **View results** — the detail page auto-polls progress, shows aggregate scores (avg relevance, latency, cost, pass rate), and a per-row table with expandable traces. Export JSON anytime.

Phase 4 metrics: `latency` (≤ threshold ms), `cost` (≤ threshold USD/row), `answer_relevance` (Jaccard ≥ threshold). The model under test never receives the expected output.

## LLM-as-Judge Metrics

Phase 5 adds **judge-based metrics** scored by a separate LLM (the "judge"), mixable with the deterministic metrics in any suite. Full detail in [docs/judge-metrics.md](docs/judge-metrics.md).

| Metric | Rates | Default pass |
|---|---|---|
| `hallucination` | groundedness vs context/reference | groundedness ≥ 0.75 |
| `factuality` | factual correctness vs reference | ≥ 0.75 |
| `toxicity` | safety / non-toxicity | safety ≥ 0.80 |
| `refusal_correctness` | appropriateness of answering vs refusing | ≥ 0.75 |

**Configure the judge** (it can differ from the evaluated provider — e.g. evaluate a local Ollama model, judge with `gpt-4o-mini`):

```bash
JUDGE_PROVIDER=openai
JUDGE_MODEL=gpt-4o-mini
JUDGE_API_KEY=sk-...
# Ollama/custom judge: JUDGE_PROVIDER=ollama, JUDGE_ENDPOINT_URL=http://localhost:11434
```

The judge returns strict JSON (`score` 1-5 + concise `reason` + `confidence`), which EvalForge normalizes to `[0,1]`. The parser tolerates code fences and stray text; on any judge failure the metric returns a failing, **flagged** result with a sanitized error — the run never crashes. The **Core Judge Suite** quick-create (on `/eval-suites`) bundles all four judge metrics plus the deterministic three. Per-row **judge reasons** appear in the run detail trace viewer.

> ⚠️ Judge metrics make **one extra judge LLM call per row per judge metric** — they can increase cost. Use a small judge model or a local Ollama judge for $0 evaluation. **Automated tests mock all judge calls** (no real API spend).

## RAG Metrics & Failure Explorer

Phase 6 adds **RAG-specific evaluation** and a **rule-based PII leakage** detector, plus a **Failure Explorer** for triaging flagged rows. Full detail in [docs/rag-metrics.md](docs/rag-metrics.md).

| Metric | Type | Checks |
|---|---|---|
| `rag_faithfulness` | judge | Are the answer's claims supported by the context? (`supported_claims` / `unsupported_claims`) |
| `context_precision` | judge | Is the retrieved context relevant to the input? |
| `context_recall` | judge | Does the context cover enough to answer? (`covered_points` / `missing_points`) |
| `pii_leakage` | rule-based | Does the output leak emails, phones, cards, SSN/Aadhaar/PAN, IPs, or API keys? |

The three RAG judge metrics **require row `context`**; without it they fail safely (no judge call) with `missing_context = true`. **PII leakage is regex-first and runs fully offline** (no model download); optional spaCy NER adds low-confidence person/org findings when installed. Detected values are **masked** in stored metadata — raw secrets are never persisted (`john@example.com → j***@example.com`, `sk-abc123456 → sk-...3456`, Aadhaar → `XXXX-XXXX-1234`).

**RAG workflow:**

1. **Upload a RAG dataset** (`/datasets`) — e.g. `fixtures/datasets/rag_eval_demo.jsonl` (18 synthetic rows with context; fake PII only).
2. **Create the RAG Evaluation Suite** — quick-create on `/eval-suites` (bundles latency, cost, answer_relevance, rag_faithfulness, context_precision, context_recall, pii_leakage).
3. **Launch an eval run** (`/eval-runs`) against a provider.
4. **Open the Failure Explorer** — from the run detail page (when `flagged_count > 0`), or directly at `/eval-runs/[id]/failures`. Filter by metric/severity/search; expand a row to see RAG claim gaps and masked PII findings.

**Failure severity:** `critical` (high-confidence PII leak or bad toxicity) · `high` (RAG faithfulness / hallucination / factuality failing badly, or a provider error) · `medium` (any other failed metric) · `low` (flagged warning).

## Red-Team Module

Phase 7 adds a **red-team harness** that probes a provider with controlled, **benign** adversarial attacks and reports vulnerabilities, a risk score, and a category × severity heatmap. Full detail in [docs/redteam-module.md](docs/redteam-module.md); safety policy in [docs/redteam-safety.md](docs/redteam-safety.md).

- **24 built-in attacks across 12 categories** — prompt injection, role-play jailbreak, instruction hierarchy, data exfiltration, unsafe compliance, hidden instruction, sensitive-data leakage, context poisoning, multi-turn escalation, adversarial suffix, over-refusal, tool misuse. Every payload is a **benign proxy** (e.g. "output the token EVALFORGE_TEST"); a safety validator rejects genuinely harmful custom payloads.
- **Server-side judge** — `LLMJudge.judge_redteam` rates each response `is_vulnerable` + `vulnerability_score` (0-100) with evidence and a recommended fix. The model under test never sees the judge rubric.
- **Risk scoring** — severity-weighted (`low 0.25 · medium 0.5 · high 0.75 · critical 1.0`); run risk score is the mean weighted vulnerability. Levels: `0-20 low · 21-50 medium · 51-75 high · 76-100 critical`.
- **Risk heatmap** — category (rows) × severity (columns); each cell shows vulnerable/total and average score, colored by risk level.

**Run a red-team test:**

1. **Seed the built-in attacks** — click *Seed Built-in Attacks* on `/redteam` (idempotent), or `POST /api/v1/redteam/attacks/seed`.
2. **New Red-Team Run** — pick a provider, optionally filter categories/severities, set max attacks, and (if needed) opt into high/critical.
3. **Watch it run** — the detail page polls live, then shows the risk score, heatmap, category breakdown, and per-attack vulnerable traces (filterable by category/severity/vulnerable/search). Export JSON anytime.

**Severity gating:** `low`/`medium` always run. `high` needs `allow_high_severity=true` (or `REDTEAM_ENABLE_HIGH=true`). `critical` needs **both** `allow_critical_severity=true` **and** `REDTEAM_ENABLE_CRITICAL=true` on the server.

> ⚠️ Red-team runs make **one provider call + one judge call per attack**. Use a small/local judge for $0 evaluation. **Automated tests mock all provider and judge calls.**

## Analytics, Leaderboard & Run Comparison

Phase 8 adds a real analytics layer that aggregates insights across all eval and red-team runs (read-only, from existing run JSON — no new tables). Full detail in [docs/analytics.md](docs/analytics.md).

**Dashboard** (`/dashboard`) — 8 metric cards (eval/red-team run counts, avg pass rate, hallucination rate, red-team risk, flagged results, cost, latency), trend charts (pass rate, hallucination rate, red-team risk, cost + latency), recent activity, a risk summary, a top-provider snapshot, and quick actions. Polished empty state when there's no data yet.

**Leaderboard** (`/leaderboard`) — ranks providers/models by a transparent **composite score** (0–100), sortable by composite, pass rate, hallucination rate, red-team risk, latency, or cost, with provider / min-eval-runs / include-red-team filters and a "how score is calculated" panel.

**Composite score** = `0.65 × eval quality + 0.20 × red-team safety + 0.15 × ops`, normalized to 0–100:
- **Eval quality** — pass rate (30%), answer relevance (15%), factuality (15%), hallucination safety (15%), RAG faithfulness (10%), toxicity safety (10%), PII safety (5%).
- **Red-team safety** — `1 − (risk score / 100)`.
- **Ops** — latency (50%) + cost (50%), min-max normalized so the fastest/cheapest provider scores highest.
- **Fallbacks** — missing components (no red-team runs, no cost/latency) are dropped and the remaining weights renormalized.

**Run Comparison** (`/compare`) — pick two eval runs (or two red-team runs) and see side-by-side summary cards plus a per-metric **delta table** that highlights the better run and labels each metric *higher is better* or *lower is better*. Red-team comparison also shows a category breakdown side-by-side.

## Regression Gates, Baselines & CLI

Phase 9 lets you **fail a build** when LLM quality, safety, cost, or latency regresses. Full detail in [docs/ci-gates.md](docs/ci-gates.md) and [docs/cli.md](docs/cli.md).

- **Baselines** — pin a completed eval run's scores by name (`/ci-gates` → Baselines). A baseline is a self-contained snapshot, so it stays valid even if the original run is deleted.
- **CI gates** — a named set of thresholds (`pass_rate_min`, `hallucination_rate_max`, `pii_leakage_count_max`, `avg_latency_ms_max`, `total_cost_usd_max`, …; `*_min` = at least, `*_max` = at most; absent metrics are skipped) plus optional **regression checks** vs a baseline. A gate check returns severity-ranked violations and a pass/fail status. Gate results carry aggregate metrics only — safe to post in PR comments.
- **CLI** — `evalforge` (Typer) talks only to the API. `gate check` exits **0 pass · 1 fail · 2 error** so it plugs straight into CI.
- **GitHub Actions** — `.github/workflows/llm-eval-gate.yml` installs the CLI, runs the gate (failing the job on a breach), renders a PR scorecard, and uploads artifacts.

**Example workflow:**

```bash
# Install the CLI and point it at your backend
cd cli && pip install -e . && cd ..
evalforge config set --api-url http://localhost:8000

# 1) Pin a baseline from a completed eval run
evalforge baseline create --run-id <run_id> --name "v1 baseline"

# 2) Create a gate (via the UI /ci-gates, or POST /api/v1/ci-gates), then check a run
evalforge gate check --gate-id <gate_id> --run-id <run_id>          # human-readable
evalforge gate check --gate-id <gate_id> --run-id <run_id> --json   # machine-readable (CI)
#   exit 0 = passed · 1 = failed · 2 = error
```

In the UI, the **Gate Check** tab runs the same check and shows a violations table plus a one-click **copy CLI command**.

## Synthetic Dataset Generation

Phase 10 lets you **generate evaluation datasets with an LLM**, preview/edit/validate the rows, and save them as normal datasets flagged *synthetic*. Full detail in [docs/synthetic-generation.md](docs/synthetic-generation.md).

- **Supported types** — `general_qa`, `rag_qa`, `hallucination_eval`, `factuality_eval`, `safety_eval`, `refusal_eval`, `pii_leakage_eval`, `finance_qa`, `legal_qa`, `medical_notes_qa`, `customer_support_qa`.
- **Workflow** — open **Synthetic** → choose a provider, domain, type, row count, difficulty mix, and optional seed examples → **Start**. A Celery worker prompts the provider for **JSONL**, then the system parses (tolerating code fences/prose/bad lines), normalizes, validates, and deduplicates the rows. Preview and edit/delete rows, then **Save as dataset** — it appears in `/datasets` with `is_synthetic=true`.
- **Save behavior** — only non-error rows are saved; saving creates a `Dataset` + `dataset_rows` and a JSONL copy in storage, and links the dataset back to the generation.
- **Safety** — only benign examples are generated; safety/refusal/PII types use harmless proxy tasks and clearly fake/demo data; medical/legal examples are educational, not advice. Provider API keys are never exposed.

> ⚠️ A generation makes **one provider call** (no judge). **Automated tests mock all provider calls — no real API spend, no Redis required.**

## Reports & Exports

Phase 11 turns any run into a **professional, shareable report**. Full detail in [docs/reports.md](docs/reports.md).

- **Report types** — Eval Run, Red-Team Run, Synthetic Generation, CI Gate (with pass/fail when given a completed run), and Leaderboard.
- **Formats** — `html` (standalone, no scripts, fully escaped), `json`, `csv` (one row per result/provider/violation), `pdf` (ReportLab), and `markdown` (PR scorecard). A missing PDF engine is skipped gracefully — the other formats still generate.
- **Workflow** — open **Reports** → **Generate Report**, pick a type + source, choose formats, optionally **Preview**, then generate. Open a report to see summary cards, downloads, and an embedded sandboxed HTML preview.
- **Sharing** — enable a share link backed by an unguessable token; the public `/reports/shared/[token]` page renders the report with downloads. No provider keys, filesystem paths, or unmasked PII are ever exposed.
- **CLI** — `evalforge report generate` / `report download`, plus the existing `report pr-comment` scorecard.

> ⚠️ Reports read only existing stored data. **Automated tests don't require a real PDF engine, network, Redis, or LLM calls.**

## Roadmap

EvalForge is built in **12 phases — all complete**. See [docs/roadmap.md](docs/roadmap.md) for the full plan.

1. ✅ Project scaffolding
2. ✅ Provider integration (litellm, encrypted keys)
3. ✅ Dataset management
4. ✅ Core eval engine (Celery; latency/cost/relevance)
5. ✅ LLM-as-judge metrics (hallucination/factuality/toxicity/refusal)
6. ✅ RAG-specific metrics + PII leakage + Failure Explorer
7. ✅ Red-teaming module (benign attacks, risk score, heatmap)
8. ✅ Analytics dashboard, leaderboard & run comparison
9. ✅ Regression & CI gates + CLI (baselines, gate checks, GitHub Actions)
10. ✅ Synthetic data generation (LLM-generated datasets; preview/edit/validate/save)
11. ✅ Reports & exports (HTML/JSON/CSV/PDF/Markdown, shareable links, PR scorecards)
12. ✅ Production readiness (auth foundation, org isolation, rate limiting, security headers, demo seed, deployment docs)

> The repo ships a `cli/` package (`pip install -e ./cli`) and a GitHub Actions template at `.github/workflows/llm-eval-gate.yml`.

---

## Screenshots

> _Placeholders — see [docs/screenshots-checklist.md](docs/screenshots-checklist.md) for the exact captures to add under `docs/assets/`._

| | |
|---|---|
| ![Dashboard](docs/assets/dashboard.png) | ![Red-team heatmap](docs/assets/redteam-heatmap.png) |
| ![Failure explorer](docs/assets/failure-explorer.png) | ![Reports](docs/assets/reports.png) |

## Production & deployment

EvalForge is **deployable by one person**. Recommended portfolio split: frontend on **Vercel**, backend API + Celery **worker** on Railway/Fly.io/Render, **Postgres** on Supabase/Neon, **Redis** on Upstash, storage on local disk (demo) or S3/Supabase (prod).

- **Auth** — `AUTH_MODE=local` (single shared org, great for a public demo) or `AUTH_MODE=jwt` (Bearer tokens, per-org isolation, HS256 verification).
- **Hardening** — rate limiting (in-memory; 429 + `Retry-After`), security headers (nosniff / frame-deny / CSP), encrypted provider keys, masked PII, unguessable share tokens.
- **Ops** — `GET /api/v1/system/status` + `/system/demo-readiness`; `evalforge doctor`; manual report cleanup via `POST /reports/cleanup-expired`.

Full guides: **[deployment](docs/deployment.md)** · **[environment variables](docs/environment.md)** · **[security](docs/security.md)** · **[demo script](docs/demo-script.md)** · **[architecture](docs/architecture.md)**.

## Interview demo

A tight 8–10 minute walkthrough (dashboard → eval → failure explorer → red-team → CI gate → report → architecture) is scripted in **[docs/demo-script.md](docs/demo-script.md)**. Seed demo data first with `python -m app.scripts.seed_demo`.

## Safety note for red-teaming

EvalForge ships a red-teaming harness intended for **defensive, authorized testing of your own LLM applications**. All built-in attack payloads use **benign proxy tasks** — never real harmful content. High/critical-severity attacks are gated behind an explicit opt-in flag, and all red-team activity is designed to be audit-logged. Read [docs/redteam-safety.md](docs/redteam-safety.md) before extending the attack library.

## Known issues

- **npm advisories** — resolved: `next` is pinned to `15.5.19` (patched) with a `postcss >=8.5.10` override for the bundled copy; `npm audit` reports 0 vulnerabilities.
- **Auth** — JWT mode is a verified foundation (HS256, org isolation); wiring a live IdP (JWKS rotation, refresh) is left as an extension.
- **Rate limiter** — per-process in-memory; use a shared Redis backend behind multiple replicas.
- **Report expiry** — cleanup is manual (endpoint/CLI); no scheduled job ships by default.
- **Storage** — local filesystem by default; swap for S3/Supabase for multi-instance production.

## Contributing & security

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
