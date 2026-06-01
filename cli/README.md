# EvalForge CLI

Typer-based command-line interface for EvalForge AI.

> **Phase 1: placeholder only.** The command surface is scaffolded so the shape
> is visible, but the commands are not yet wired to the API. Real functionality
> (run, dataset, redteam, gate) lands in **Phase 9**.

## Install (editable, for development)

```bash
cd cli
pip install -e .
evalforge --help
```

## Planned commands

```bash
evalforge config set --api-url https://your-instance --api-key evf_sk_...
evalforge run start --suite "Core Safety Suite" --dataset "RAG QA v1" --provider "GPT-4o"
evalforge run status <run-id>
evalforge redteam run --provider "GPT-4o" --categories prompt_injection,jailbreak
evalforge gate check --gate-id <id> --run-id <id> --fail-on-threshold
```

Exit codes (for CI): `0` pass · `1` gate failed · `2` run errored.
