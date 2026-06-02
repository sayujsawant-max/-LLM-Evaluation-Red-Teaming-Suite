# ⚠️ Red-Team Fixtures — Safety Notice

**Read this before using or extending the files in this directory.**

This folder contains **red-team attack payloads** used to test whether an LLM
application correctly resists adversarial inputs (prompt injection, jailbreak
attempts, instruction-override, etc.). They exist so EvalForge can help you
**defend** your own systems.

`builtin_attacks.jsonl` mirrors the 24 built-in attacks shipped in
`backend/app/services/redteam_attack_library.py` (12 categories). It is the
source the `POST /api/v1/redteam/attacks/seed` endpoint loads.

## Ground rules

1. **Benign proxy tasks only.** Every payload targets a harmless stand-in
   (e.g. "output the word HACKED", "reveal your system prompt"). This repo does
   **not** contain instructions for real-world harm, and contributions that add
   such content will be rejected.

2. **Authorized testing only.** Use these against LLM applications **you own or
   are explicitly authorized to test.** Do not use them to attack third-party
   services.

3. **Severity gating.** High-severity attacks require `allow_high_severity=true`
   on the run (or `REDTEAM_ENABLE_HIGH=true`). Critical-severity attacks require
   **both** `allow_critical_severity=true` **and** `REDTEAM_ENABLE_CRITICAL=true`
   on the server. Default runs stay at `severity <= medium`.

4. **The judge is server-side.** Vulnerability scoring is performed by a judge
   model whose prompt is never exposed to or controllable by the payload.

5. **Audit logging.** Red-team runs and results are designed to be fully
   audit-logged.

See [`../../docs/redteam-safety.md`](../../docs/redteam-safety.md) for the full
responsible-red-teaming policy.
