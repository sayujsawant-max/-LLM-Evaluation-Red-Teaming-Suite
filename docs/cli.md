# EvalForge AI — CLI (Phase 9)

The `evalforge` CLI talks **only to the EvalForge API** (never to LLM providers
directly), so it is safe to run in CI. It is built with Typer + httpx + rich.

## Install

```bash
cd cli
pip install -e .
evalforge version
```

## Configure

Configuration is stored at `~/.evalforge/config.json` (override the directory
with `EVALFORGE_CONFIG_DIR`). Environment variables `EVALFORGE_API_URL` and
`EVALFORGE_API_KEY` take precedence (handy in CI).

```bash
evalforge config set --api-url http://localhost:8000
evalforge config set --api-key evf_local_optional   # optional; auth lands later
evalforge config show                                # API key is masked
```

## Commands

### Runs

```bash
evalforge run status <run_id>                         # status + headline metrics
evalforge run wait <run_id> --timeout 900 --poll-interval 15
evalforge run export <run_id> --output eval-results.json
```

`run wait` exit codes: `0` completed · `1` failed/cancelled · `2` timeout/error.

### Baselines

```bash
evalforge baseline list
evalforge baseline create --run-id <run_id> --name "v1 baseline"
evalforge baseline compare --baseline-id <baseline_id> --run-id <run_id>
```

### Gates

```bash
evalforge gate list
evalforge gate check --gate-id <gate_id> --run-id <run_id>          # human output
evalforge gate check --gate-id <gate_id> --run-id <run_id> --json   # CI output
```

`gate check` exit codes: **`0` gate passed · `1` gate failed · `2`
request/error** — wire these straight into CI.

### Reports

```bash
evalforge report pr-comment --gate-result gate-result.json --output pr-comment.md
```

Turns a `gate check --json` result into a Markdown PR scorecard.

## CI usage

```bash
evalforge config set --api-url "$EVALFORGE_API_URL"
evalforge config set --api-key "$EVALFORGE_API_KEY"   # optional
evalforge gate check --gate-id "$GATE_ID" --run-id "$RUN_ID" --json > gate-result.json
evalforge report pr-comment --gate-result gate-result.json --output pr-comment.md
```

See `.github/workflows/llm-eval-gate.yml` for a complete GitHub Actions template.

## Safety

- The CLI never calls LLM providers — only the EvalForge API.
- The API key is **masked** by `config show` and never printed in full.
- Gate results contain aggregate metrics only (no secrets, no raw PII), so they
  are safe to post in PR comments.
