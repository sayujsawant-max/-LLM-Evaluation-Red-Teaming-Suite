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

## Provider endpoint SSRF guard
Custom/Ollama providers store an `endpoint_url` passed to litellm as `api_base`.
`app/services/url_safety.py` validates it before any request: the scheme must be
http(s), and in production (`PROVIDER_ENDPOINT_ALLOW_PRIVATE=false`) hosts that
resolve to private/loopback/link-local/reserved addresses (e.g. the cloud
metadata endpoint `169.254.169.254`) are blocked. An optional
`PROVIDER_ENDPOINT_ALLOWLIST` restricts to a fixed set of hosts. The guard runs
in both `LLMClient` paths and both `LLMJudge` paths.
- **Residual risk (documented):** DNS is resolved at validation time, so a
  TOCTOU/DNS-rebind between validation and litellm's own resolution, or an HTTP
  redirect to an internal host, is not fully covered. For hardened deployments
  use the allowlist and/or network egress controls.

## Rate limiting
A fixed-window limiter (`app/middleware.py`) applies a per-minute budget to all
API calls and a stricter per-hour budget to expensive POSTs (eval-runs, red-team
runs, synthetic generation, report generation, provider test, pairwise compare).
Exceeding a limit returns `429` with a `Retry-After` header. The backend is
pluggable via `RATE_LIMIT_BACKEND`: `memory` (per-process, default) or `redis`
(shared across replicas via `REDIS_URL`); Redis is optional and falls back to
in-memory if unreachable.

## Metrics endpoint
`GET /metrics` exposes Prometheus counters/histograms (eval completions +
latency by provider *type*, judge calls). No secrets, keys, or PII. It is
unauthenticated by design (for scrapers); restrict it at the network layer in
production if you don't want it public.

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
- **SSRF guard is resolve-time** — see the residual-risk note above; pair with
  the allowlist / egress controls for hardened deployments.
- **npm advisories** — resolved: `next` is pinned to the patched `15.5.19` and a
  `postcss >=8.5.10` override covers Next's bundled copy; `npm audit` reports 0
  vulnerabilities. See the README "Known issues".

## Reporting a vulnerability
See [SECURITY.md](../SECURITY.md).
