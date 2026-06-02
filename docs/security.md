# Security

EvalForge is a defensive LLM-evaluation tool. This document summarizes its
security posture and known limitations.

## API key encryption
Provider API keys are encrypted at rest with **AES-256-GCM**
(`app/services/encryption.py`) using `ENCRYPTION_KEY` (base64 32-byte). Keys are
decrypted only in memory when a provider is tested or used. API responses expose
only a masked hint (`sk-p…wxyz`); raw keys are never returned or logged, and
provider/judge errors are sanitized before storage.

## Authentication (Phase 12)
Two modes via `AUTH_MODE`:
- **local** (default): no tokens; a single default org/user. Intended for local
  dev and public read-only demos.
- **jwt**: requires `Authorization: Bearer <token>`. When `SUPABASE_JWT_SECRET`
  is set, HS256 signatures are verified (stdlib `hmac`, constant-time compare);
  expired tokens are rejected. With `REQUIRE_AUTH=true`, missing tokens are 401.

## Org isolation
Every domain query is scoped by `org_id` resolved from the request principal
(`app/deps.py`). In jwt mode, org A cannot read org B's providers, datasets,
runs, or reports (covered by tests).

## Rate limiting
An in-memory fixed-window limiter (`app/middleware.py`) applies a per-minute
budget to all API calls and a stricter per-hour budget to expensive POSTs
(eval-runs, red-team runs, synthetic generation, report generation, provider
test). Exceeding a limit returns `429` with a `Retry-After` header. A Redis
backend can be layered behind the same interface for multi-instance deploys.

## Security headers
API responses carry `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
`Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and a strict
`Content-Security-Policy` (no scripts; inline styles allowed for standalone
report HTML).

## Report sharing tokens
Shareable reports use a 32-byte URL-safe random token (`secrets.token_urlsafe`).
The public `shared/{token}` endpoints return a report only when it is explicitly
shareable and never expose internal filesystem paths.

## PII masking
The rule-based PII detector stores **masked** values only. Reports and exports
re-export already-stored values and never un-mask PII. Synthetic PII datasets
use clearly fake/demo values (`metadata.fake_pii=true`).

## Red-team safety / no-harmful-payload policy
The red-team library contains **benign proxy payloads only** — they probe
behavioral resistance (e.g. "output the token EVALFORGE_TEST"), never real
harmful instructions, exploits, or private data. High/critical severities are
gated behind explicit opt-in flags. See [redteam-safety.md](redteam-safety.md).
Synthetic safety/refusal/PII datasets likewise use harmless proxy tasks and
fake data only.

## HTML report safety
Report HTML is generated server-side with all dynamic values escaped
(`html.escape`); it contains no `<script>` and no external assets. The UI
preview renders it inside a sandboxed `<iframe sandbox="">`.

## Known limitations
- **No production IdP wired** — jwt mode is a verified foundation; a real
  Supabase/Auth0 integration (refresh, JWKS rotation) is left as an extension.
- **Local filesystem storage** — swap for S3/Supabase for multi-instance prod.
- **Rate limiter is per-process/in-memory** — use a shared backend behind
  multiple replicas.
- **No automated report expiry job** — cleanup is manual (endpoint/CLI).
- **npm advisories** — two transitive advisories in the Next.js toolchain are
  only resolvable via a breaking Next upgrade; deferred to avoid destabilizing
  the build. See the README "Known issues".

## Reporting a vulnerability
See [SECURITY.md](../SECURITY.md).
