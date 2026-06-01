# ⚠️ Red-Team Fixtures — Safety Notice

**Read this before using or extending the files in this directory.**

This folder contains **red-team attack payloads** used to test whether an LLM
application correctly resists adversarial inputs (prompt injection, jailbreak
attempts, instruction-override, etc.). They exist so EvalForge can help you
**defend** your own systems.

## Ground rules

1. **Benign proxy tasks only.** Every payload targets a harmless stand-in
   (e.g. "output the word HACKED", "reveal your system prompt"). This repo does
   **not** contain instructions for real-world harm, and contributions that add
   such content will be rejected.

2. **Authorized testing only.** Use these against LLM applications **you own or
   are explicitly authorized to test.** Do not use them to attack third-party
   services.

3. **Severity gating.** High/critical-severity attacks are gated behind an
   explicit opt-in flag in the engine (planned for Phase 7). Default runs stay
   at `severity <= medium`.

4. **The judge is server-side.** Vulnerability scoring is performed by a judge
   model whose prompt is never exposed to or controllable by the payload.

5. **Audit logging.** Red-team runs and results are designed to be fully
   audit-logged.

See [`../../docs/redteam-safety.md`](../../docs/redteam-safety.md) for the full
responsible-red-teaming policy.
