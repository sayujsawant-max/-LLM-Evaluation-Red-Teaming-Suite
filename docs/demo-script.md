# Interview demo script (8–10 minutes)

A tight walkthrough that shows the whole evaluation → red-team → CI → reporting
loop. Seed demo data first so nothing depends on live LLM calls:

```bash
# backend host
python -m app.scripts.seed_demo
```

Then open the frontend (http://localhost:3000) and follow along.

---

### 0. One-liner (15s)
> "EvalForge is an observability layer for LLM apps — evaluate quality, red-team
> for safety, gate CI/CD on regressions, and export shareable reports. Full
> stack: FastAPI + Celery + Postgres, Next.js UI, and a CLI."

### 1. Dashboard (1 min)
Open **/dashboard**. Point out the headline cards (pass rate, hallucination
rate, red-team risk, cost), the trend charts, and recent activity. "All of this
aggregates from real run data — no extra tables."

### 2. Leaderboard (1 min)
Open **/leaderboard**. Show the composite score ranking GPT-4o vs Claude.
Open the "how the score is calculated" panel: 0.65 quality + 0.20 safety + 0.15
ops, with missing components renormalized.

### 3. Dataset upload (1 min)
Open **/datasets**. Show a seeded dataset, then the upload dialog: drop a JSONL,
watch it validate + preview before saving. Mention versioning + synthetic flag.

### 4. Launch an eval run (1 min)
Open **/eval-runs**. (Demo data already has completed runs.) Open a completed
run → scorecard with per-metric aggregates, cost, latency, tokens. Mention runs
execute async on a Celery worker.

### 5. Trace / failure explorer (1.5 min)
From the run, open **Failure Explorer**. Expand a flagged row to show the model
output, the LLM-judge reasoning, and the failing metric. "This is how you debug
*why* a model failed, not just that it did."

### 6. RAG metrics (30s)
Point out RAG faithfulness / context precision / recall and the rule-based PII
detector (masked values only).

### 7. Red-team (1 min)
Open **/redteam** → a completed run → the **risk heatmap** (category × severity)
and a vulnerable trace with evidence + recommended fix. Stress: **benign proxy
payloads only**, severity-gated.

### 8. CI gate failure (1 min)
Open **/ci-gates** → **Gate Check** tab → run the seeded "Demo quality gate"
against a run. Show the pass/fail, the violation table, and the copyable CLI
command. "This is what fails a PR — `evalforge gate check` exits non-zero."

### 9. Generate a report (1 min)
Open **/reports** → **Generate Report** → pick the eval run → preview → generate
HTML+JSON+CSV+PDF. Open the report detail (embedded HTML preview), then **Share**
to mint a public link and open **/reports/shared/[token]**.

### 10. Architecture + wrap (1 min)
Open **/settings** to show the live system status + module list, then sketch the
architecture: Next.js → FastAPI (auth-aware, rate-limited, security-headered) →
Celery worker → Postgres + Redis + object storage, with a Typer CLI and a
GitHub Actions eval gate.

> Closing line: "Twelve phases, ~280 offline tests, no real API calls in CI, and
> deployable by one person."

---

### Backup: CLI demo
```bash
evalforge doctor                       # backend/db/redis/storage/reportlab health
evalforge gate check --gate-id <id> --run-id <id>   # exits 0/1/2
evalforge report generate --type leaderboard --formats html,json
```
