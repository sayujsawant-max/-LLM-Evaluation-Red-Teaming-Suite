# Contributing to EvalForge AI

Thanks for your interest! EvalForge is built to be approachable for a single
developer. This guide gets you to green tests fast.

## Project layout
- `backend/` — FastAPI + async SQLAlchemy + Alembic + Celery.
- `frontend/` — Next.js (App Router) + TypeScript + Tailwind.
- `cli/` — Typer CLI (`evalforge`).
- `docs/` — architecture, per-feature, deployment, security, demo docs.
- `fixtures/` — safe, benign sample datasets.

## Local setup
```bash
# Backend
cd backend
python -m venv .venv && . .venv/Scripts/activate   # or source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env                          # set ENCRYPTION_KEY
alembic upgrade head                                # needs Postgres; tests use SQLite
uvicorn app.main:app --reload

# Worker (separate shell)
celery -A app.workers.celery_app:celery_app worker --loglevel=info

# Frontend
cd frontend && npm install && npm run dev

# CLI
pip install -e ./cli
```

Seed demo data (offline, no API calls):
```bash
python -m app.scripts.seed_demo
```

## Quality gates (run before opening a PR)
```bash
# Backend
cd backend
python -m pytest -q
python -m ruff check app tests
python -m black --check app tests

# CLI
cd cli && python -m pytest -q

# Frontend
cd frontend
npm run lint
npx tsc --noEmit
npm run build
```

## Conventions
- Python: ruff + black (line length 90); type hints expected. No real network /
  LLM / Redis calls in tests — mock the `litellm` wrapper, the Celery enqueue,
  and the judge.
- TypeScript: ESLint + Prettier; reuse the existing UI primitives in
  `components/ui/`.
- Keep changes phase-scoped and avoid rewriting working modules.

## Safety rules (important)
- The red-team library and synthetic safety datasets use **benign proxy
  payloads only** — never add real harmful content, exploits, or private data.
- Never commit secrets. Provider keys are encrypted at rest; fixtures must use
  fake/demo data only.

## Pull requests
- Keep PRs focused; include a clear description and test evidence.
- See the PR template. By contributing you agree your work is under the MIT
  License.
