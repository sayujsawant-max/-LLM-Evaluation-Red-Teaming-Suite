# Environment variables

All backend config is read from the environment (and a local `.env` in dev) via
`backend/app/config.py`. Copy [`.env.example`](../.env.example) to `.env` and
fill in values. Nothing secret is hard-coded.

## Core
| Variable | Default | Purpose |
|----------|---------|---------|
| `ENVIRONMENT` | `development` | `development` \| `staging` \| `production`. |
| `LOG_LEVEL` | `INFO` | Log verbosity. |
| `STORAGE_DIR` | `storage` | Local dir for dataset + report files (relative to the backend cwd). |
| `MAX_DATASET_ROWS` | `5000` | Hard cap on uploaded dataset rows. |

## Auth (Phase 12)
| Variable | Default | Purpose |
|----------|---------|---------|
| `AUTH_MODE` | `local` | `local` (no tokens) or `jwt` (Bearer required). |
| `REQUIRE_AUTH` | `false` | In jwt mode, reject requests without a token. |
| `SUPABASE_JWT_SECRET` | _(empty)_ | HS256 secret; if set, JWT signatures are verified. |
| `SUPABASE_PROJECT_URL` | _(empty)_ | Optional IdP reference. |
| `DEFAULT_ORG_SLUG` | `local-dev` | Org used in local mode. |
| `DEFAULT_USER_EMAIL` | `local@evalforge.dev` | User used in local mode. |

## Database
| Variable | Default | Purpose |
|----------|---------|---------|
| `DATABASE_URL` | `postgresql+asyncpg://evalforge:evalforge@localhost:5432/evalforge` | Async SQLAlchemy URL. |

## Redis / Celery
| Variable | Default | Purpose |
|----------|---------|---------|
| `REDIS_URL` | `redis://localhost:6379/0` | Celery broker + result backend; also enables the Redis health check. |

## Providers (optional convenience for local dev)
| Variable | Default | Purpose |
|----------|---------|---------|
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` | _(empty)_ | Fallback keys; the UI stores per-provider keys encrypted instead. |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama endpoint. |
| `ENCRYPTION_KEY` | `change-me` | **Required in prod.** base64 32-byte key for AES-256-GCM provider-key encryption. |

## Judge (Phase 5)
| Variable | Default | Purpose |
|----------|---------|---------|
| `JUDGE_PROVIDER` | `openai` | Judge provider. |
| `JUDGE_MODEL` | `gpt-4o-mini` | Judge model (separate from the evaluated model). |
| `JUDGE_API_KEY` | _(empty)_ | Judge API key. |
| `JUDGE_ENDPOINT_URL` | _(empty)_ | Base URL for Ollama/custom judge. |
| `JUDGE_TEMPERATURE` / `JUDGE_TIMEOUT_SECONDS` / `JUDGE_MAX_RETRIES` | `0` / `60` / `2` | Judge call tuning. |

## Eval engine
| Variable | Default | Purpose |
|----------|---------|---------|
| `EVAL_BATCH_SIZE` | `5` | Rows per provider batch. |
| `EVAL_MAX_RETRIES` | `2` | Provider retries. |
| `EVAL_PROVIDER_TIMEOUT_SECONDS` | `60` | Per-call timeout. |

## Red-team (Phase 7)
| Variable | Default | Purpose |
|----------|---------|---------|
| `REDTEAM_ENABLE_HIGH` | `false` | Allow high-severity attacks (still benign proxies). |
| `REDTEAM_ENABLE_CRITICAL` | `false` | Allow critical-severity attacks. |
| `REDTEAM_MAX_ATTACKS_PER_RUN` | `50` | Cap per run. |

## Synthetic (Phase 10)
| Variable | Default | Purpose |
|----------|---------|---------|
| `SYNTHETIC_MAX_ROWS` | `200` | Cap per generation. |
| `SYNTHETIC_DEFAULT_ROWS` | `50` | Default row count. |
| `SYNTHETIC_GENERATION_TIMEOUT_SECONDS` | `60` | Generation timeout budget. |

## Reports (Phase 11)
Reports reuse `STORAGE_DIR`. PDF rendering uses `reportlab` (in `requirements.txt`);
if absent, PDF is skipped and other formats still generate.

## Rate limiting (Phase 12)
| Variable | Default | Purpose |
|----------|---------|---------|
| `RATE_LIMIT_ENABLED` | `true` | Master switch (in-memory; no Redis required). |
| `RATE_LIMIT_DEFAULT_PER_MINUTE` | `120` | Per-client per-minute budget for all API calls. |
| `RATE_LIMIT_EXPENSIVE_PER_HOUR` | `20` | Per-client per-hour budget for expensive POSTs (eval/red-team/synthetic/report/provider-test). |
| `RATE_LIMIT_BACKEND` | `memory` | `memory` (per-process) or `redis` (shared across workers, uses `REDIS_URL`). Falls back to memory if Redis is unreachable. |
| `REPORT_CLEANUP_INTERVAL_SECONDS` | `3600` | Interval for the Celery-beat sweep of expired report artifacts; `0` disables it (manual cleanup via endpoint/CLI still works). |

## Frontend
| Variable | Default | Purpose |
|----------|---------|---------|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Browser-visible backend base URL. |
| `FRONTEND_URL` | `http://localhost:3000` | Backend-side: demo-readiness + absolute share links. |
| `BACKEND_CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated allowed origins. |
