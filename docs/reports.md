# Reports & Exports (Phase 11)

EvalForge can turn any eval run, red-team run, synthetic generation, CI gate
check, or the analytics leaderboard into a professional, shareable report —
rendered as HTML, JSON, CSV, PDF, and Markdown.

## Architecture

```
POST /reports  ─▶ ReportService.generate_report
                     │
   1. ReportDataCollector.collect_*  ──▶ structured report_data (summary,
                     │                    meta, sections, csv) from existing
                     │                    tables + AnalyticsService/CIGateService
   2. for each requested format:
        RENDERERS[fmt](report_data) ──▶ bytes   (json/csv/html/pdf/markdown)
        report_storage.save_report_file(...)    (local FS, traversal-guarded)
   3. persist report_artifacts row (metadata + summary + storage_paths)
                     │
   GET /reports/{id}/download?format=…  ──▶ streams the stored file
   POST /reports/{id}/share             ──▶ random share_token + share_url
   GET /reports/shared/{token}[/download] ──▶ token-gated public access
```

Key modules:

- `app/schemas/reports.py` — request/response schemas + `ReportType` / `ReportFormat`.
- `app/models/entities.py::ReportArtifact` — report metadata row (migration `0005`).
- `app/services/report_data.py` (`ReportDataCollector`) — per-type data collection.
- `app/services/report_renderers/` — `json`, `csv`, `html`, `pdf`, `markdown`
  renderers + `base.ReportRenderUnavailable` / content-type maps.
- `app/services/report_storage.py` — local file storage, share-token generation.
- `app/services/report_gen.py` (`ReportService`) — orchestration, CRUD, share.
- `app/routers/reports.py` — `/api/v1/reports` endpoints.

Reused, not rewritten: `eval_runs`/`eval_results`, `redteam_runs`/`redteam_results`,
`synthetic_generations`, `AnalyticsService`, `CIGateService`, `baselines`,
`storage` conventions.

## Data collection

`report_data` is a single JSON-serializable shape consumed by every renderer:

```
{ report_type, title, description, generated_at,
  summary: {label: value},        # headline metrics
  meta:    [[key, value], ...],    # metadata rows
  sections:[ {heading, kind, ...} ],  # kind: metrics|table|keyvalue|text
  csv:     {columns: [...], rows: [{col: val}]} }
```

- **Eval run** — status, pass rate, row/flagged counts, cost/tokens/latency,
  metric breakdown, top failures, optional all-results; CSV is one row per
  eval result (or only flagged rows with *failures only*).
- **Red-team run** — risk score, vulnerability rate, category & severity
  breakdowns, top vulnerable attacks + recommended fixes; CSV is one row per
  attack result.
- **Synthetic generation** — config, status, requested/generated/valid/duplicate/
  issue counts, validation issues, preview rows; CSV is one row per generated row.
- **CI gate** — gate metadata, thresholds, and (when a completed eval run is
  supplied) pass/fail, violations, regressions, and a recommended action; CSV is
  one row per violation. The collected data also carries the full gate-check dict
  used by the Markdown scorecard.
- **Leaderboard** — analytics overview, provider leaderboard table, composite
  score formula, risk summary; CSV is one row per provider/model.

## Renderers & formats

| Format | Content type | Notes |
|--------|--------------|-------|
| `json` | application/json | Pretty, safe serialization of UUID/datetime/Decimal. |
| `csv`  | text/csv | One row per result/provider/violation; valid even when empty. |
| `html` | text/html | Standalone — inline CSS, **no scripts, no external assets**, all values escaped. |
| `pdf`  | application/pdf | ReportLab; behind a clean interface (see below). |
| `markdown` | text/markdown | PR scorecard for CI gates; concise summary otherwise. |

### PDF fallback behavior

`pdf_renderer.render` imports ReportLab lazily. If ReportLab is unavailable it
raises `ReportRenderUnavailable`, which the service records in
`summary.errors["pdf"]` and **skips** — HTML/JSON/CSV still generate. A report
only fails (HTTP 400) if *every* requested format fails.

## API examples

```bash
# Generate an eval-run report (HTML + JSON + CSV)
curl -X POST localhost:8000/api/v1/reports -H 'Content-Type: application/json' -d '{
  "report_type": "eval_run", "source_id": "<RUN_UUID>",
  "formats": ["html","json","csv"], "include_failures_only": true
}'

# Preview without saving
curl -X POST localhost:8000/api/v1/reports/preview -d '{"report_type":"leaderboard"}'

# Download a format
curl -L "localhost:8000/api/v1/reports/<ID>/download?format=html" -o report.html

# Share, then fetch publicly by token
curl -X POST localhost:8000/api/v1/reports/<ID>/share
curl "localhost:8000/api/v1/reports/shared/<TOKEN>"
curl -L "localhost:8000/api/v1/reports/shared/<TOKEN>/download?format=pdf" -o report.pdf

# CI gate report with pass/fail (needs a completed eval run)
curl -X POST localhost:8000/api/v1/reports -d '{
  "report_type":"ci_gate","source_id":"<GATE_UUID>","run_id":"<RUN_UUID>",
  "formats":["markdown","json"]
}'
```

## CLI examples

```bash
evalforge report generate --type eval_run --source-id <run_id> \
  --formats html,json,csv --title "Eval Run Report"
evalforge report download --report-id <report_id> --format html --output report.html

# CI gate scorecard from a saved gate-check JSON (unchanged from Phase 9):
evalforge report pr-comment --gate-result gate-result.json --output pr-comment.md
```

`report generate` prints the new report id and available formats; `report
download` writes the file. Both exit `0` on success and `2` on request/error.
The CLI never prints secrets.

## UI workflow

1. Open **Reports** → **Generate Report**.
2. Pick a report type and source item (none for Leaderboard; CI gate optionally
   takes a completed eval run for pass/fail), choose formats and toggles, and
   optionally **Preview** the summary before generating.
3. Open a report's detail page to see summary cards, download buttons, and an
   embedded (sandboxed) HTML preview.
4. **Share** to mint an unguessable link; the public `/reports/shared/[token]`
   page renders the report with downloads but no app chrome.

## Shareable report security

- Share tokens are 32-byte URL-safe random strings (`secrets.token_urlsafe`).
- The shared endpoints return a report only when `is_shareable` is true.
- Responses never include raw filesystem paths, provider API keys, or unmasked
  PII; HTML output escapes all dynamic values and the preview iframe uses an
  empty `sandbox` (no script execution).

## Limitations

- Storage is the local filesystem (`{STORAGE_DIR}/reports/...`), matching the
  dataset storage backend; swap for S3/Supabase later without touching callers.
- Reports are point-in-time snapshots — regenerate to reflect newer data.
- `expires_at` exists on the model but automatic expiry/cleanup is not yet
  enforced (Phase 12 polish).
- PDF layout is intentionally simple (title, summary, key metrics, tables).
- No auth yet — shared links rely solely on token unguessability.
