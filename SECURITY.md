# Security Policy

## Reporting a vulnerability
Please **do not** open a public issue for security vulnerabilities. Instead,
email the maintainer (see the GitHub profile linked from this repository) with:
- a description of the issue and its impact,
- steps to reproduce (a minimal PoC if possible),
- any suggested remediation.

You'll get an acknowledgement, and we'll work on a fix and coordinated
disclosure.

## Scope & posture
EvalForge is a **defensive** LLM-evaluation tool. Highlights (full detail in
[docs/security.md](docs/security.md)):
- Provider API keys are encrypted at rest (AES-256-GCM) and never returned or
  logged.
- `AUTH_MODE=local|jwt`; jwt verifies HS256 signatures and scopes data by org.
- Rate limiting + security headers on the API.
- Shared reports use unguessable tokens; PII is stored masked; HTML output is
  escaped and script-free.
- The red-team library is **benign proxy payloads only** — no real harmful
  content. See [docs/redteam-safety.md](docs/redteam-safety.md).

## Supported versions
This is a portfolio/educational project; the `main` branch receives fixes.

## Known limitations
See "Known limitations" in [docs/security.md](docs/security.md) and the README.
