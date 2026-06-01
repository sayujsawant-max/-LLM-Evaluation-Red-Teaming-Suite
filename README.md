# EvalForge AI — LLM Evaluation & Red-Teaming Suite

[![Tests](https://github.com/sayujsawant-max/-LLM-Evaluation-Red-Teaming-Suite/actions/workflows/test.yml/badge.svg)](https://github.com/sayujsawant-max/-LLM-Evaluation-Red-Teaming-Suite/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)
![Next.js 15](https://img.shields.io/badge/Next.js-15-black.svg)

> **Measure, break, and improve your LLM systems.**

EvalForge AI is a full-stack, open-source platform for **evaluating, benchmarking, and adversarially testing** large language model applications. Connect any LLM provider, build evaluation suites across 20+ metrics (hallucination, RAG faithfulness, toxicity, PII leakage, jailbreak resistance, and more), run asynchronous batched eval jobs against a red-teaming harness, and surface results as interactive scorecards, risk heatmaps, regression timelines, and CI/CD pass-fail gates.

> ⚠️ **This repository is in active development.** Phases 1–3 are complete: project scaffold, database schema, API skeleton, SaaS-style UI shell, Docker Compose, docs, tests; the **provider integration layer** (register/test/manage OpenAI, Anthropic, Gemini, Ollama, custom endpoints with encrypted key storage); and **dataset management** (upload/validate/preview/version JSONL & CSV datasets). The eval engine, red-team harness, and auth land in later phases — see the [Roadmap](docs/roadmap.md).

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
| Queue | Redis (Celery wired up in a later phase) |
| CLI | Typer |
| Local dev | Docker Compose |
| Tooling | ruff + black (Python), ESLint + Prettier (TS), pytest |

---

## Quick start (Docker Compose)

```bash
cp .env.example .env          # adjust values if needed
docker compose up --build
```

Then open:
- Frontend → http://localhost:3000
- API docs → http://localhost:8000/docs
- Health   → http://localhost:8000/api/v1/health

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

## Roadmap

EvalForge is built in **12 phases**. Phases 1–3 are complete. See [docs/roadmap.md](docs/roadmap.md) for the full plan.

1. ✅ Project scaffolding
2. ✅ Provider integration (litellm, encrypted keys)
3. ✅ Dataset management
4. Core eval engine (Celery)
5. LLM-as-judge metrics
6. RAG-specific metrics
7. Red-teaming module
8. Dashboard & leaderboard
9. Regression & CI gates + CLI
10. Synthetic data generation
11. Reports & exports
12. Polish & production-readiness

---

## Safety note for red-teaming

EvalForge ships a red-teaming harness intended for **defensive, authorized testing of your own LLM applications**. All built-in attack payloads use **benign proxy tasks** — never real harmful content. High/critical-severity attacks are gated behind an explicit opt-in flag, and all red-team activity is designed to be audit-logged. Read [docs/redteam-safety.md](docs/redteam-safety.md) before extending the attack library.

## License

[MIT](LICENSE)
