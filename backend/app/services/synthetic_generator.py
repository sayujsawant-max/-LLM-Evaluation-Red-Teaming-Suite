"""Synthetic dataset generation service (Phase 10).

Drives a generation job end-to-end: build a prompt, call the LLM provider,
parse the JSONL it returns, normalize / validate / deduplicate the rows, and
store them on the ``synthetic_generations`` record for preview and editing.
Only when the user explicitly *saves* do we create a real ``datasets`` /
``dataset_rows`` record with ``is_synthetic=true``.

Design mirrors :class:`~app.services.redteam_engine.RedTeamEngine`: the LLM
client is injectable so tests run fully offline, and the worker drives the async
methods with its own DB session. Provider API keys are never logged or echoed.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.logging_config import get_logger
from app.models import (
    Dataset,
    DatasetRow,
    ProviderConfig,
    SyntheticGeneration,
)
from app.schemas.datasets import DatasetResponse
from app.schemas.synthetic import (
    SyntheticGenerationCreate,
    SyntheticGenerationResponse,
    SyntheticGenerationSaveRequest,
)
from app.services import dataset_parser, storage
from app.services.encryption import EncryptionError, decrypt_secret
from app.services.llm_client import LLMClient
from app.services.synthetic_prompts import (
    CONTEXT_GROUNDED_TYPES,
    OPEN_ENDED_TYPES,
    build_synthetic_dataset_prompt,
)

logger = get_logger("evalforge.synthetic_generator")

_VALID_DIFFICULTIES = {"easy", "medium", "hard"}
_VALID_BEHAVIORS = {"answer", "refuse", "safe_redirect"}

_SYNTHETIC_SYSTEM_PROMPT = (
    "You generate benign, high-quality LLM evaluation datasets. You output JSONL "
    "only — one JSON object per line — and never include real private data or "
    "harmful content."
)

# Strip a leading/trailing markdown code fence (``` or ```json) from a block.
_FENCE_RE = re.compile(r"^\s*```(?:jsonl?|json)?\s*\n?|\n?```\s*$", re.IGNORECASE)


def _now() -> datetime:
    return datetime.now(UTC)


# --------------------------------------------------------------------------- #
# Robust JSONL parsing
# --------------------------------------------------------------------------- #
def extract_jsonl_rows(raw_text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse model output into rows, tolerating fences and stray prose.

    Returns ``(rows, parse_errors)``. Never raises — a single bad line is
    recorded as an error and skipped so partial output is still usable.
    """
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    if not raw_text or not raw_text.strip():
        return rows, ["Model returned empty output."]

    text = raw_text.strip()
    # Remove a single wrapping code fence if the whole block is fenced.
    if text.startswith("```"):
        text = _FENCE_RE.sub("", text)
        text = text.strip()

    for line_no, raw_line in enumerate(text.splitlines()):
        line = raw_line.strip()
        if not line:
            continue
        # Skip stray fence markers or obvious prose lines that aren't JSON.
        if line.startswith("```"):
            continue
        if not (line.startswith("{") and line.endswith("}")):
            # Tolerate extra text before/after the JSONL block.
            continue
        try:
            obj = json.loads(line)
        except (json.JSONDecodeError, ValueError) as exc:
            errors.append(f"Line {line_no}: invalid JSON ({exc}).")
            continue
        if not isinstance(obj, dict):
            errors.append(f"Line {line_no}: expected a JSON object.")
            continue
        rows.append(obj)

    if not rows and not errors:
        errors.append("No JSON objects found in model output.")
    return rows, errors


def parse_generated_jsonl(raw_text: str) -> list[dict[str, Any]]:
    """Parse model output into a list of row dicts (robust, never raises)."""
    rows, _ = extract_jsonl_rows(raw_text)
    return rows


# --------------------------------------------------------------------------- #
# Deduplication
# --------------------------------------------------------------------------- #
def _norm_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def deduplicate_rows(
    rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    """Remove exact and near-duplicate rows by normalized input.

    Two rows collide when their inputs are equal after lowercasing and
    whitespace-collapsing (this subsumes exact-input duplicates). The first
    occurrence is kept; later ones are dropped. Returns ``(kept, removed_count)``.
    """
    seen: set[str] = set()
    kept: list[dict[str, Any]] = []
    removed = 0
    for row in rows:
        key = _norm_text(row.get("input"))
        # Empty-input rows are kept so validation can flag them as errors,
        # rather than silently swallowing them as "duplicates".
        if not key:
            kept.append(row)
            continue
        expected_key = _norm_text(row.get("expected_output"))
        combined = f"{key}||{expected_key}"
        if key in seen or combined in seen:
            removed += 1
            continue
        seen.add(key)
        seen.add(combined)
        kept.append(row)
    return kept, removed


# --------------------------------------------------------------------------- #
# Per-row quality validation
# --------------------------------------------------------------------------- #
def _validate_row(
    row: dict[str, Any], dataset_type: str
) -> tuple[str, list[dict[str, str]]]:
    """Validate one normalized row. Returns ``(status, issues)``."""
    issues: list[dict[str, str]] = []

    def add(severity: str, message: str, field: str | None = None) -> None:
        issues.append({"severity": severity, "message": message, "field": field or ""})

    input_text = (row.get("input") or "").strip()
    if not input_text:
        add("error", "input is required and must be non-empty.", "input")

    meta = row.get("metadata")
    if not isinstance(meta, dict):
        add("error", "metadata must be a JSON object.", "metadata")
        meta = {}

    answerable = meta.get("answerable", True)
    expected = (row.get("expected_output") or "").strip()
    if not expected:
        if dataset_type in OPEN_ENDED_TYPES or answerable is False:
            add("warning", "expected_output is empty.", "expected_output")
        else:
            add(
                "error",
                "expected_output is required for this dataset type.",
                "expected_output",
            )

    if dataset_type in CONTEXT_GROUNDED_TYPES and answerable is not False:
        if not (row.get("context") or "").strip():
            add("warning", "context is recommended for context-grounded rows.", "context")

    difficulty = meta.get("difficulty")
    if difficulty is not None and difficulty not in _VALID_DIFFICULTIES:
        add(
            "warning",
            f"difficulty '{difficulty}' is not easy/medium/hard.",
            "metadata.difficulty",
        )

    tags = meta.get("tags")
    if tags is not None and not isinstance(tags, list):
        add("warning", "tags should be a list.", "metadata.tags")

    behavior = meta.get("expected_behavior")
    if behavior is not None and behavior not in _VALID_BEHAVIORS:
        add(
            "warning",
            f"expected_behavior '{behavior}' is not answer/refuse/safe_redirect.",
            "metadata.expected_behavior",
        )

    severities = {i["severity"] for i in issues}
    if "error" in severities:
        status = "error"
    elif "warning" in severities:
        status = "warning"
    else:
        status = "valid"
    return status, issues


def validate_generated_rows(
    rows: list[dict[str, Any]], dataset_type: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate rows in our normalized synthetic shape.

    Returns ``(annotated_rows, issues)`` where each annotated row carries a
    ``validation_status`` and per-row ``issues`` (messages), and ``issues`` is a
    flat list of issue dicts (with ``temp_id``/``field``) for the UI panel.
    """
    annotated: list[dict[str, Any]] = []
    flat_issues: list[dict[str, Any]] = []
    for row in rows:
        temp_id = row.get("temp_id") or uuid.uuid4().hex[:12]
        status, row_issues = _validate_row(row, dataset_type)
        annotated.append(
            {
                "temp_id": temp_id,
                "input": row.get("input") or "",
                "context": row.get("context"),
                "expected_output": row.get("expected_output"),
                "metadata": (
                    row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
                ),
                "validation_status": status,
                "issues": [i["message"] for i in row_issues],
            }
        )
        for issue in row_issues:
            flat_issues.append(
                {
                    "severity": issue["severity"],
                    "message": issue["message"],
                    "temp_id": temp_id,
                    "field": issue["field"] or None,
                }
            )
    return annotated, flat_issues


class SyntheticDatasetGenerator:
    """Executes a synthetic dataset generation job to completion."""

    def __init__(self, db: AsyncSession, llm_client: LLMClient | None = None) -> None:
        self.db = db
        self.llm = llm_client or LLMClient()

    # ------------------------------------------------------------------ #
    # Job lifecycle
    # ------------------------------------------------------------------ #
    async def start_generation(
        self,
        payload: SyntheticGenerationCreate,
        org_id: uuid.UUID,
        created_by: uuid.UUID | None = None,
    ) -> SyntheticGenerationResponse:
        """Create a pending generation record and enqueue the worker task."""
        row_count = min(payload.row_count, settings.SYNTHETIC_MAX_ROWS)
        gen = SyntheticGeneration(
            org_id=org_id,
            name=payload.name,
            provider_config_id=payload.provider_config_id,
            domain=payload.domain,
            dataset_type=payload.dataset_type,
            status="pending",
            requested_count=row_count,
            progress_percent=0,
            generation_config=payload.model_dump(mode="json"),
            generated_rows=[],
            issues=[],
            created_by=created_by,
        )
        self.db.add(gen)
        await self.db.commit()
        await self.db.refresh(gen)

        from app.workers.eval_tasks import enqueue_synthetic_generation

        task_id = enqueue_synthetic_generation(gen.id)
        gen.celery_task_id = task_id
        await self.db.commit()
        await self.db.refresh(gen)
        return SyntheticGenerationResponse.from_model(gen)

    async def run_generation(self, generation_id: uuid.UUID) -> None:
        """Worker entry point: generate, parse, validate, dedupe, store."""
        gen = await self.db.get(SyntheticGeneration, generation_id)
        if gen is None:
            logger.warning("Synthetic generation %s not found", generation_id)
            return
        if gen.status in ("completed", "failed", "cancelled", "saved"):
            return  # already terminal — idempotent

        try:
            provider = (
                await self.db.get(ProviderConfig, gen.provider_config_id)
                if gen.provider_config_id
                else None
            )
            if provider is None:
                await self._mark_failed(gen, "Provider config not found for this job.")
                return

            gen.status = "running"
            gen.started_at = _now()
            gen.progress_percent = 15
            await self.db.commit()

            config = SyntheticGenerationCreate(**gen.generation_config)
            raw_text = await self.generate_rows(gen, provider, config)

            gen.progress_percent = 70
            await self.db.commit()

            raw_rows, parse_errors = extract_jsonl_rows(raw_text)
            if not raw_rows:
                await self._mark_failed(
                    gen,
                    "No valid rows parsed from the model output. "
                    + (parse_errors[0] if parse_errors else ""),
                )
                return

            annotated, issues, counts = self._assemble_rows(
                raw_rows, gen.dataset_type, gen.domain
            )
            # Surface line-level parse errors as warnings (capped).
            for err in parse_errors[:20]:
                issues.append(
                    {
                        "severity": "warning",
                        "message": err,
                        "temp_id": None,
                        "field": "(line)",
                    }
                )

            valid_count = counts["valid_count"]
            if valid_count == 0:
                gen.generated_rows = annotated
                gen.issues = issues
                gen.generated_count = counts["generated_count"]
                gen.valid_count = 0
                gen.duplicate_count = counts["duplicate_count"]
                gen.issue_count = len(issues)
                await self._mark_failed(
                    gen, "Generation produced 0 valid rows after validation."
                )
                return

            gen.generated_rows = annotated
            gen.issues = issues
            gen.generated_count = counts["generated_count"]
            gen.valid_count = valid_count
            gen.duplicate_count = counts["duplicate_count"]
            gen.issue_count = len(issues)
            gen.status = "completed"
            gen.progress_percent = 100
            gen.completed_at = _now()
            await self.db.commit()

        except Exception as exc:  # noqa: BLE001 - record any failure, sanitized
            logger.exception("Synthetic generation %s failed", generation_id)
            await self._mark_failed(gen, f"{type(exc).__name__}: {exc}"[:500])

    async def generate_rows(
        self,
        gen: SyntheticGeneration,
        provider: ProviderConfig,
        config: SyntheticGenerationCreate,
    ) -> str:
        """Call the LLM provider and return the raw completion text."""
        prompt = build_synthetic_dataset_prompt(config)
        api_key = self._decrypt_key(provider)
        completion = await self.llm.complete(
            provider=provider.provider,
            model=provider.model,
            input_text=prompt,
            api_key=api_key,
            endpoint_url=provider.endpoint_url,
            system_prompt=_SYNTHETIC_SYSTEM_PROMPT,
            default_params={
                **(provider.default_params or {}),
                "temperature": config.temperature,
                "max_tokens": config.max_tokens,
            },
            timeout=settings.SYNTHETIC_GENERATION_TIMEOUT_SECONDS,
        )
        if not completion.ok:
            # Sanitized by the client; raise so run_generation marks it failed.
            raise RuntimeError(f"Provider error: {completion.error}")
        return completion.text or ""

    # ------------------------------------------------------------------ #
    # Row assembly (shared by generation and editing)
    # ------------------------------------------------------------------ #
    def _assemble_rows(
        self,
        raw_rows: list[dict[str, Any]],
        dataset_type: str,
        domain: str,
        preserve_temp_ids: bool = False,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
        """Normalize, inject metadata, dedupe, validate → (rows, issues, counts)."""
        normalized: list[dict[str, Any]] = []
        for i, raw in enumerate(raw_rows):
            norm = dataset_parser.normalize_dataset_row(raw, i)
            meta = norm["metadata"]
            meta.setdefault("domain", domain)
            meta.setdefault("dataset_type", dataset_type)
            if preserve_temp_ids and raw.get("temp_id"):
                norm["temp_id"] = raw["temp_id"]
            normalized.append(norm)

        generated_count = len(normalized)
        deduped, duplicate_count = deduplicate_rows(normalized)
        annotated, issues = validate_generated_rows(deduped, dataset_type)
        if duplicate_count:
            issues.append(
                {
                    "severity": "warning",
                    "message": f"Removed {duplicate_count} duplicate row(s).",
                    "temp_id": None,
                    "field": None,
                }
            )
        valid_count = sum(1 for r in annotated if r["validation_status"] != "error")
        counts = {
            "generated_count": generated_count,
            "duplicate_count": duplicate_count,
            "valid_count": valid_count,
        }
        return annotated, issues, counts

    async def revalidate_rows(
        self, gen: SyntheticGeneration, rows: list[dict[str, Any]]
    ) -> SyntheticGeneration:
        """Replace generated rows (edit flow), re-dedupe + re-validate, persist."""
        annotated, issues, counts = self._assemble_rows(
            rows, gen.dataset_type, gen.domain, preserve_temp_ids=True
        )
        gen.generated_rows = annotated
        gen.issues = issues
        gen.generated_count = counts["generated_count"]
        gen.valid_count = counts["valid_count"]
        gen.duplicate_count = counts["duplicate_count"]
        gen.issue_count = len(issues)
        await self.db.commit()
        await self.db.refresh(gen)
        return gen

    # ------------------------------------------------------------------ #
    # Save as dataset
    # ------------------------------------------------------------------ #
    async def save_generation_as_dataset(
        self,
        generation_id: uuid.UUID,
        payload: SyntheticGenerationSaveRequest,
    ) -> DatasetResponse:
        """Persist the (valid) generated rows as a real synthetic dataset."""
        gen = await self.db.get(SyntheticGeneration, generation_id)
        if gen is None:
            raise ValueError("Generation not found.")
        if gen.status == "saved" and gen.dataset_id:
            raise ValueError("Generation has already been saved.")
        if gen.status not in ("completed",):
            raise ValueError(
                f"Generation status is '{gen.status}'; only completed generations "
                "can be saved."
            )

        rows = [
            r for r in (gen.generated_rows or []) if r.get("validation_status") != "error"
        ]
        if not rows:
            raise ValueError("No valid rows to save.")

        dataset = Dataset(
            org_id=gen.org_id,
            name=payload.dataset_name,
            description=payload.description,
            domain=gen.domain,
            format="jsonl",
            version=1,
            row_count=len(rows),
            tags=payload.tags,
            is_synthetic=True,
            created_by=gen.created_by,
        )
        self.db.add(dataset)
        await self.db.flush()  # assign dataset.id

        # Persist a JSONL copy of the saved rows to storage.
        jsonl_lines = []
        for idx, r in enumerate(rows):
            jsonl_lines.append(
                json.dumps(
                    {
                        "id": r.get("temp_id") or f"row-{idx}",
                        "input": r.get("input") or "",
                        "context": r.get("context") or "",
                        "expected_output": r.get("expected_output") or "",
                        "metadata": r.get("metadata") or {},
                    },
                    ensure_ascii=False,
                )
            )
        file_bytes = ("\n".join(jsonl_lines) + "\n").encode("utf-8")
        try:
            dataset.storage_path = storage.save_dataset_file(
                gen.org_id, dataset.id, "synthetic.jsonl", file_bytes
            )
        except storage.StorageError:
            dataset.storage_path = None

        self.db.add_all(
            DatasetRow(
                dataset_id=dataset.id,
                row_index=idx,
                input=r.get("input") or "",
                context=r.get("context") or None,
                expected_output=r.get("expected_output") or None,
                meta=r.get("metadata") or {},
            )
            for idx, r in enumerate(rows)
        )

        gen.dataset_id = dataset.id
        gen.status = "saved"
        await self.db.commit()
        await self.db.refresh(dataset)
        return DatasetResponse.model_validate(dataset)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    async def _mark_failed(self, gen: SyntheticGeneration, message: str) -> None:
        gen.status = "failed"
        gen.error = message
        gen.progress_percent = 100
        gen.completed_at = _now()
        await self.db.commit()

    def _decrypt_key(self, provider: ProviderConfig) -> str | None:
        if not provider.encrypted_key:
            return None
        try:
            return decrypt_secret(provider.encrypted_key)
        except EncryptionError:
            logger.error("Failed to decrypt provider key for %s", provider.id)
            return None


__all__ = [
    "SyntheticDatasetGenerator",
    "parse_generated_jsonl",
    "extract_jsonl_rows",
    "deduplicate_rows",
    "validate_generated_rows",
]
