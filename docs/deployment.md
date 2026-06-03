# Deployment

EvalForge is designed to be **deployable by one person**. The simplest path is
Docker Compose on a single host; the recommended portfolio path splits the
frontend, backend, worker, and managed data services.

## Recommended portfolio deployment

| Component | Suggested host |
|-----------|----------------|
| Frontend (Next.js) | **Vercel** |
| Backend API (FastAPI) | **Railway / Fly.io / Render** (web service) |
| Worker (Celery) | Same provider, **worker** service (same image + env) |
| PostgreSQL | **Supabase / Neon** |
| Redis | **Upstash** |
| Storage | local disk for a demo; **Supabase Storage / S3** for production |

### One-click: Render Blueprint

The repo root ships [`render.yaml`](../render.yaml) — a Render Blueprint that
provisions Postgres + Redis + the API (web) + Celery worker + beat in one go,
runs `alembic upgrade head` as a pre-deploy step, and turns on the SSRF guard
(`PROVIDER_ENDPOINT_ALLOW_PRIVATE=false`) and Redis-backed rate limiting in
production. Render Dashboard → **New → Blueprint** → pick the repo, then fill the
`sync: false` secrets (`ENCRYPTION_KEY`, `FRONTEND_URL`, `BACKEND_CORS_ORIGINS`).
The app auto-normalizes Render's `postgres://` connection string to the async
driver, so `DATABASE_URL` works unchanged. Pair it with the Vercel frontend
([`frontend/vercel.json`](../frontend/vercel.json)). If you prefer to wire
services by hand, follow the manual steps below.

## 1. Provision data services
- Create a Postgres database → copy its connection string as
  `DATABASE_URL` (use the `postgresql+asyncpg://` driver prefix).
- Create a Redis instance → copy its URL as `REDIS_URL`.

## 2. Backend env checklist
Set these on the API **and** worker services (they share config):

```
ENVIRONMENT=production
DATABASE_URL=postgresql+asyncpg://USER:PASS@HOST:5432/DB
REDIS_URL=redis://:PASS@HOST:6379/0
ENCRYPTION_KEY=<base64 32-byte key>        # REQUIRED — see below
AUTH_MODE=jwt                              # or "local" for a public read-only demo
REQUIRE_AUTH=true                          # if AUTH_MODE=jwt
SUPABASE_JWT_SECRET=<your idp HS256 secret>
BACKEND_CORS_ORIGINS=https://your-frontend.vercel.app
FRONTEND_URL=https://your-frontend.vercel.app
RATE_LIMIT_ENABLED=true
JUDGE_PROVIDER=openai
JUDGE_MODEL=gpt-4o-mini
JUDGE_API_KEY=<judge key, or use a local model>
```

Generate an encryption key:
```bash
python -c "import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

## 3. Migrate the database
```bash
alembic upgrade head
```
On the prod compose example this runs automatically via the one-shot `migrate`
service before the API starts.

## 4. Run the services
```bash
# API
uvicorn app.main:app --host 0.0.0.0 --port 8000
# Worker (same image + env)
celery -A app.workers.celery_app:celery_app worker --loglevel=info
```

## 5. Frontend (Vercel)
- Root directory: `frontend/`
- Build command: `next build` (default)
- Env: `NEXT_PUBLIC_API_URL=https://your-backend-host`
- Make sure the backend's `BACKEND_CORS_ORIGINS` includes the Vercel URL.

## 6. CORS setup
`BACKEND_CORS_ORIGINS` must list the exact frontend origin(s). Mismatched
origins are the most common "it works locally but not in prod" failure.

## 7. Auth mode
- **Public read-only demo:** `AUTH_MODE=local` (single shared org). Anyone can
  use the UI; fine for a portfolio demo with no real keys.
- **Multi-tenant:** `AUTH_MODE=jwt`, `REQUIRE_AUTH=true`, set
  `SUPABASE_JWT_SECRET`. The frontend must send `Authorization: Bearer <token>`.
  Org/user are derived from token claims (`org_slug`, `email`).

## 8. Storage note
The default storage backend is the local filesystem (`STORAGE_DIR`). On
ephemeral hosts (Fly.io/Render) attach a **persistent volume** mounted at
`/app/storage`, or implement an S3/Supabase storage backend behind the existing
`storage` / `report_storage` interfaces. Datasets and reports both live here.

## 9. Report storage note
Generated reports (HTML/JSON/CSV/PDF) are stored under `STORAGE_DIR/reports/`.
Set up a periodic call to `POST /api/v1/reports/cleanup-expired` (or
`evalforge report cleanup-expired`) if you set report `expires_at`.

## 10. Seed demo data
```bash
python -m app.scripts.seed_demo          # idempotent
python -m app.scripts.seed_demo --reset  # clear local-org data first
```

## Docker Compose (single host)
```bash
cp .env.example .env        # set ENCRYPTION_KEY at minimum
docker compose up --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.scripts.seed_demo
```
A production-style example with baked images, a migration step, and a persistent
storage volume lives in [`docker-compose.prod.example.yml`](../docker-compose.prod.example.yml).

## Common deployment errors
- **`ENCRYPTION_KEY` invalid** → must be base64-encoded 32 bytes. Provider key
  storage/decryption fails otherwise.
- **CORS errors in the browser** → add the frontend origin to
  `BACKEND_CORS_ORIGINS`.
- **Worker not processing jobs** → it needs the *same* `REDIS_URL` +
  `DATABASE_URL` as the API.
- **`relation does not exist`** → run `alembic upgrade head`.
- **PDF reports missing** → ensure `reportlab` installed (it's in
  `requirements.txt`); otherwise PDF is skipped gracefully.

## Screenshots / demo GIFs

The README references images under `docs/assets/`. Capture them against a
running instance (local or deployed) with the Playwright helper:

```bash
cd frontend
npx playwright install chromium                       # one-time
BASE_URL=http://localhost:3000 node ../scripts/capture-screenshots.mjs
```

It writes a PNG per route into `docs/assets/`. See
[`screenshots-checklist.md`](screenshots-checklist.md) for the shot list. (This
needs a browser + a running frontend, so it can't run in the headless CI box —
run it locally or point `BASE_URL` at the deployed Vercel URL.)

## ⚠️ Cost control for LLM calls
Eval runs, red-team runs, and synthetic generation make **real provider API
calls** and cost real money. Use small/local models (Ollama) for demos, keep
dataset sizes modest, and rely on the **demo seed** (which fabricates results
with **no** API calls) for interviews. Rate limits protect the expensive
endpoints but do not cap provider spend.
