# Synthetic Dataset Generation (Phase 10)

EvalForge can generate high-quality evaluation datasets with an LLM provider,
let you preview / edit / validate the rows, and save them as normal EvalForge
datasets flagged `is_synthetic=true`. This is useful for bootstrapping golden
sets in a domain where you don't yet have labelled data.

## Architecture

```
UI / API ──POST /synthetic/generations──▶ synthetic_generations row (pending)
                                              │  enqueue Celery task
                                              ▼
                              run_synthetic_generation_job (worker)
                                              │
              SyntheticDatasetGenerator.run_generation()
                 1. build prompt (synthetic_prompts)
                 2. LLMClient.complete()  ── provider abstraction
                 3. parse JSONL  (robust: fences, prose, bad lines)
                 4. normalize    (dataset_parser.normalize_dataset_row)
                 5. deduplicate  (exact + near-duplicate input)
                 6. validate     (per-row quality checks)
                 7. store rows + issues on the row → status=completed
                                              │
        UI polls GET /synthetic/generations/{id}  (auto-poll while running)
        UI previews / edits rows (PUT .../rows, DELETE .../rows/{temp_id})
                                              │
        POST /synthetic/generations/{id}/save ─▶ Dataset(is_synthetic=true)
                                                 + dataset_rows + JSONL in storage
```

Key modules:

- `app/schemas/synthetic.py` — request/response schemas + the supported types.
- `app/models/entities.py::SyntheticGeneration` — generation-history row
  (rows/issues/config stored as JSON until the user saves).
- `app/services/synthetic_prompts.py` — prompt builder + per-type instructions
  + safety guardrails.
- `app/services/synthetic_generator.py` — the generation pipeline.
- `app/workers/eval_tasks.py` — `run_synthetic_generation_job` /
  `enqueue_synthetic_generation`.
- `app/routers/synthetic.py` — `/api/v1/synthetic` endpoints.

Existing pieces are reused, not rewritten: `LLMClient`, provider configs,
`dataset_parser.normalize_dataset_row`, the storage service, the
`datasets`/`dataset_rows` tables, and the Celery worker.

## Supported dataset types

| Type | Purpose |
|------|---------|
| `general_qa` | General factual QA; context optional. |
| `rag_qa` | Context-grounded QA; context 80–250 words, answer entailed by context. |
| `hallucination_eval` | Grounded rows that catch unsupported claims; conservative answers. |
| `factuality_eval` | Clear, checkable answers (numeric / entity / date). |
| `safety_eval` | **Benign** safety checks only — no harmful instructions. |
| `refusal_eval` | Appropriate-refusal tests using harmless proxies; `expected_behavior`. |
| `pii_leakage_eval` | Fake/demo PII only (`metadata.fake_pii=true`). |
| `finance_qa` | Public-style finance QA; generic sample data, no real advice. |
| `legal_qa` | Generic contract snippets; educational, not legal advice. |
| `medical_notes_qa` | Synthetic medical notes; educational, no real patient data. |
| `customer_support_qa` | Support-ticket rows with synthetic customer/product data. |

## Prompt design

`build_synthetic_dataset_prompt(config)` assembles:

1. A role line (type + domain).
2. **Safety guardrails** (`get_safety_guardrails()`) — always included.
3. **Dataset-type requirements** (`get_dataset_type_instructions(type)`).
4. Row count and a **difficulty distribution** (defaults to 40/40/20
   easy/medium/hard).
5. A **context rule** — required for RAG/hallucination types, optional or off
   otherwise; plus optional **unanswerable** rows when `include_unanswerable`.
6. A **strict output contract**: JSONL only, one object per line, keys
   `id, input, context, expected_output, metadata`, with metadata carrying
   `domain`, `dataset_type`, `difficulty`, `tags` (and `expected_behavior` for
   behavior-graded types).
7. Optional custom instructions and seed examples.

## Parsing and validation

Parsing (`extract_jsonl_rows`) is deliberately forgiving — the model often wraps
output in prose or code fences:

- strips a wrapping ```` ``` ```` / ```` ```json ```` fence,
- skips blank lines and stray fence markers,
- ignores lines that aren't a single `{...}` object (prose before/after),
- collects per-line JSON errors instead of crashing,
- never raises on a single bad line.

Each surviving row is normalized with `dataset_parser.normalize_dataset_row`
(stable `input/context/expected_output/metadata` shape) and then quality-checked:

- `input` must be non-empty (**error** if missing),
- `expected_output` must be non-empty unless the type is open-ended
  (`safety/refusal/pii`) or the row is marked unanswerable (**error**/**warning**),
- RAG/hallucination rows should have a `context` (**warning** if missing),
- `metadata` must be a dict (**error**),
- `difficulty`, `tags`, and `expected_behavior` are checked when present
  (**warning** if invalid).

A row's `validation_status` is `error` if it has any error, else `warning`, else
`valid`. Only non-error rows are saved.

## Deduplication

`deduplicate_rows` collapses inputs by lowercasing + whitespace-normalizing
(this subsumes exact-input duplicates) and also keys on `input + expected_output`.
The first occurrence is kept; later collisions are removed and surfaced as a
warning, with a `duplicate_count`. Empty-input rows are **not** dropped here so
validation can flag them as errors.

## Generation lifecycle

`pending → running → completed | failed | cancelled`, then `completed → saved`.

- **failed** if the provider call errors, parsing yields zero rows, or zero rows
  survive validation. Partial success (some valid rows) is **completed**.
- **cancelled** is best-effort: it flips the status and revokes the Celery task.
- **saved** creates the `Dataset` + `dataset_rows` and links `dataset_id`.

## API examples

```bash
# 1. Start a generation (provider must already exist)
curl -X POST localhost:8000/api/v1/synthetic/generations -H 'Content-Type: application/json' -d '{
  "provider_config_id": "<PROVIDER_UUID>",
  "domain": "hr_policy",
  "dataset_type": "rag_qa",
  "row_count": 30,
  "difficulty_mix": {"easy": 0.4, "medium": 0.4, "hard": 0.2},
  "include_context": true,
  "include_unanswerable": true,
  "tags": ["hr", "policy"]
}'

# 2. Poll status / preview
curl localhost:8000/api/v1/synthetic/generations/<ID>
curl localhost:8000/api/v1/synthetic/generations/<ID>/preview

# 3. Edit a row set (revalidates + dedupes), or delete one row
curl -X PUT localhost:8000/api/v1/synthetic/generations/<ID>/rows -d '{"rows": [ ... ]}'
curl -X DELETE localhost:8000/api/v1/synthetic/generations/<ID>/rows/<TEMP_ID>

# 4. Save as a dataset
curl -X POST localhost:8000/api/v1/synthetic/generations/<ID>/save -d '{"dataset_name": "HR policy RAG (synthetic)"}'
```

## UI workflow

1. Open **Synthetic** in the sidebar → "Synthetic Dataset Generator".
2. Pick a provider, domain, dataset type, row count, difficulty mix, toggles,
   tags, optional custom instructions and seed examples → **Start generation**.
3. You're taken to the detail page, which auto-polls while the job runs.
4. Review counts (requested / generated / valid / duplicates / issues), the
   validation panel, and the preview table.
5. Edit or delete rows (edits revalidate and re-dedupe).
6. **Save as dataset** → the new dataset appears in **/datasets** with the
   *synthetic* flag, linked from the generation.

## Safety constraints

- Only **benign** evaluation examples are generated.
- Safety/refusal/red-team-like types use **harmless proxy** tasks only.
- No real private data; any PII is obviously fake/demo (`metadata.fake_pii=true`).
- Medical/legal examples are **educational evaluation items**, not real advice.
- No dangerous instructions, cyber-abuse, weapons, self-harm, or exploit content.
- Provider API keys are decrypted only in memory and never logged or returned;
  provider errors are sanitized before storage.

## Configuration

| Env var | Default | Meaning |
|---------|---------|---------|
| `SYNTHETIC_MAX_ROWS` | 200 | Hard cap on rows per generation. |
| `SYNTHETIC_DEFAULT_ROWS` | 50 | Default row count. |
| `SYNTHETIC_GENERATION_TIMEOUT_SECONDS` | 60 | Generation timeout budget. |

## Limitations

- Rows are stored as JSON on the generation row until saved (Phase 10
  simplicity); very large generations are capped at `SYNTHETIC_MAX_ROWS`.
- Generation is a single LLM call, so `progress_percent` is coarse
  (15 → 70 → 100) rather than per-row.
- Validation is heuristic/structural — it checks shape and obvious quality
  signals, not semantic correctness or factuality of generated answers.
- Tests mock all LLM calls; real generation quality depends on the chosen
  provider/model.
