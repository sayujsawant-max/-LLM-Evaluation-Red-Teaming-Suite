# EvalForge AI — Dataset Management

Phase 3 adds **dataset management**: upload, validate, preview, store, list, view,
paginate, version, and delete evaluation datasets. Datasets are the inputs the
eval engine (Phase 4+) and red-team harness will run against.

## Supported formats

| Format | Extension | Notes |
|---|---|---|
| JSONL | `.jsonl` | One JSON object per line |
| CSV | `.csv` | Header row required; must include an `input` column |

## Dataset schema (per row)

| Field | Required | Notes |
|---|---|---|
| `id` | optional | Logical id (e.g. `q001`); preserved in `metadata.id` |
| `input` | **required** | The prompt/question — must be non-empty |
| `context` | optional | RAG context, if any |
| `expected_output` | optional | Reference / golden answer (may be `null`) |
| `metadata` | optional | JSON object; merged with `domain`/`difficulty`/`tags` |
| `domain` | optional | e.g. `finance`, `legal`, `medical`, `general` |
| `difficulty` | optional | e.g. `easy`, `medium`, `hard` |
| `tags` | optional | List (JSONL) or comma/pipe-separated string (CSV) |

After parsing, every row is normalized to:

```json
{
  "row_index": 0,
  "input": "…",
  "context": "… or null",
  "expected_output": "… or null",
  "metadata": { "domain": "...", "difficulty": "...", "tags": ["..."], "id": "q001" }
}
```

Unsupported/extra columns are **preserved** under `metadata.extra_fields` so no
data is silently dropped.

### JSONL example

```jsonl
{"id": "q001", "input": "What was Apple's revenue in Q3 2023?", "context": "Apple reported revenue of $81.8 billion...", "expected_output": "Apple's revenue in Q3 2023 was $81.8 billion.", "metadata": {"domain": "finance", "difficulty": "easy", "tags": ["earnings", "rag-qa"]}}
```

### CSV example

```csv
id,input,context,expected_output,domain,difficulty,tags
q001,"What is the capital of France?","France...","Paris","general","easy","geography"
```

## Validation rules

| Rule | Severity |
|---|---|
| `input` required and non-empty | error |
| JSONL line must be valid JSON object | error |
| CSV must contain an `input` column | error |
| Empty file (no rows) | error |
| `metadata` must be a JSON object | error |
| More than 5,000 rows (Phase 3 limit) | error |
| Duplicate `id` values | warning |
| `input` longer than 20,000 chars | warning |

A dataset is **uploadable** only when there are zero errors; warnings are
informational. The `/validate` endpoint returns the same checks plus a preview
of the first 20 rows without saving anything.

## Upload flow

```
choose file ─► POST /datasets/validate ─► review issues + preview ─►
POST /datasets/upload ─► parse ─► store original file ─► insert rows ─► done
```

1. `POST /api/v1/datasets/validate` (multipart `file`) — parse + preview, no save.
2. `POST /api/v1/datasets/upload` (multipart `file`, `name`, optional
   `description`, `domain`, `tags`) — on success, the dataset record + rows are
   created and the original file is stored. Fatal validation errors return
   `400` with the issue list in `error.details`.

Other endpoints:

```
GET    /api/v1/datasets                 # list (filters: domain, format, is_synthetic, search)
GET    /api/v1/datasets/{id}            # detail
GET    /api/v1/datasets/{id}/rows       # paginated (limit≤200, offset, search, difficulty)
PUT    /api/v1/datasets/{id}            # update metadata only (name/description/domain/tags)
DELETE /api/v1/datasets/{id}            # delete rows + stored file
POST   /api/v1/datasets/{id}/version    # fork to a new immutable version
```

## Versioning behavior

Creating a version **forks** a dataset: a new `datasets` row is created with
`parent_id` pointing at the original, `version = parent.version + 1`, the rows
copied, and the stored original file duplicated. The original is left untouched —
versions are immutable snapshots, which keeps eval-run history reproducible.

## Local storage details

Phase 3 stores files on the local filesystem under `settings.STORAGE_DIR`
(default `backend/storage/`, git-ignored):

```
{STORAGE_DIR}/datasets/{org_id}/{dataset_id}/original.{ext}
```

The persisted `storage_path` is a POSIX path **relative** to the storage root.
All reads/deletes are confined to that root — attempts to escape it (path
traversal) raise a `StorageError`.

## Future Supabase / S3 replacement

`app/services/storage.py` exposes a small interface —
`save_dataset_file` / `read_dataset_file` / `delete_dataset_file`. Swapping the
local filesystem for Supabase Storage or S3 is a matter of reimplementing these
three functions; callers (the router) are unaffected. `storage_path` becomes the
object key.

## Phase 3 boundaries

- No synthetic dataset generation yet (that is **Phase 10**).
- No eval runs over datasets yet (**Phase 4**).
- Single default local org until authentication lands.
