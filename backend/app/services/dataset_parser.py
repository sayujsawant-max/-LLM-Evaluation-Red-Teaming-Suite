"""Parsing, validation, and normalization of uploaded evaluation datasets.

Supports JSONL (one JSON object per line) and CSV. Output is a list of
*normalized* rows with a stable shape::

    {
        "row_index": 0,
        "input": "…",            # required, non-empty
        "context": "…" | None,
        "expected_output": "…" | None,
        "metadata": { ... },      # includes domain/difficulty/tags/id + extra_fields
    }

Validation never raises for data problems — it collects
:class:`DatasetValidationIssue` entries (severity ``error`` or ``warning``). The
caller decides whether any ``error`` is fatal.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from typing import Any

from app.config import settings

# Top-level keys that map to first-class row fields; everything else on a row is
# preserved under ``metadata.extra_fields``.
KNOWN_FIELDS = {
    "id",
    "input",
    "context",
    "expected_output",
    "metadata",
    "domain",
    "difficulty",
    "tags",
}

MAX_INPUT_CHARS = 20_000
PREVIEW_LIMIT = 20


@dataclass
class DatasetValidationIssue:
    severity: str  # "error" | "warning"
    message: str
    row: int | None = None
    field: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "message": self.message,
            "row": self.row,
            "field": self.field,
        }


@dataclass
class ParsedDataset:
    rows: list[dict[str, Any]]
    row_count: int
    issues: list[DatasetValidationIssue]
    detected_format: str
    preview_rows: list[dict[str, Any]] = field(default_factory=list)

    @property
    def has_fatal_errors(self) -> bool:
        return any(i.severity == "error" for i in self.issues)


class DatasetParseError(Exception):
    """Raised only for structural problems that prevent parsing entirely."""


# --------------------------------------------------------------------------- #
# Normalization
# --------------------------------------------------------------------------- #
def _coerce_tags(value: Any) -> list[str] | None:
    if value is None or value == "":
        return None
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        # CSV cells: allow comma or pipe separated tags.
        parts = [p.strip() for p in value.replace("|", ",").split(",")]
        return [p for p in parts if p] or None
    return [str(value)]


def _opt_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text != "" else None


def normalize_dataset_row(row: dict[str, Any], index: int) -> dict[str, Any]:
    """Convert a raw parsed row into the normalized shape."""
    metadata: dict[str, Any] = {}
    raw_meta = row.get("metadata")
    if isinstance(raw_meta, dict):
        metadata.update(raw_meta)

    # Promote known descriptive fields into metadata (top-level or from metadata).
    for key in ("domain", "difficulty"):
        if row.get(key) not in (None, ""):
            metadata[key] = row[key]
    tags = _coerce_tags(row.get("tags"))
    if tags is None and isinstance(raw_meta, dict):
        tags = _coerce_tags(raw_meta.get("tags"))
    if tags is not None:
        metadata["tags"] = tags
    if row.get("id") not in (None, ""):
        metadata["id"] = str(row["id"])

    # Preserve any unsupported columns/keys.
    extra = {
        k: v for k, v in row.items() if k not in KNOWN_FIELDS and v not in (None, "")
    }
    if extra:
        metadata["extra_fields"] = extra

    return {
        "row_index": index,
        "input": _opt_str(row.get("input")) or "",
        "context": _opt_str(row.get("context")),
        "expected_output": _opt_str(row.get("expected_output")),
        "metadata": metadata,
    }


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def validate_dataset_rows(rows: list[dict[str, Any]]) -> list[DatasetValidationIssue]:
    """Validate raw parsed rows, returning a list of issues (errors + warnings)."""
    issues: list[DatasetValidationIssue] = []

    if not rows:
        issues.append(
            DatasetValidationIssue("error", "Dataset is empty (no rows found).")
        )
        return issues

    if len(rows) > settings.MAX_DATASET_ROWS:
        issues.append(
            DatasetValidationIssue(
                "error",
                f"Dataset has {len(rows)} rows, exceeding the Phase 3 limit of "
                f"{settings.MAX_DATASET_ROWS}.",
            )
        )

    seen_ids: set[str] = set()
    for index, row in enumerate(rows):
        input_value = row.get("input")
        if input_value is None or str(input_value).strip() == "":
            issues.append(
                DatasetValidationIssue(
                    "error", "'input' is required and must be non-empty.", index, "input"
                )
            )
        elif len(str(input_value)) > MAX_INPUT_CHARS:
            issues.append(
                DatasetValidationIssue(
                    "warning",
                    f"'input' is very long ({len(str(input_value))} chars).",
                    index,
                    "input",
                )
            )

        meta = row.get("metadata")
        if meta is not None and not isinstance(meta, dict):
            issues.append(
                DatasetValidationIssue(
                    "error", "'metadata' must be a JSON object.", index, "metadata"
                )
            )

        row_id = row.get("id")
        if row_id not in (None, ""):
            key = str(row_id)
            if key in seen_ids:
                issues.append(
                    DatasetValidationIssue(
                        "warning", f"Duplicate id '{key}'.", index, "id"
                    )
                )
            seen_ids.add(key)

    return issues


# --------------------------------------------------------------------------- #
# Parsers
# --------------------------------------------------------------------------- #
def _finalize(
    raw_rows: list[dict[str, Any]],
    issues: list[DatasetValidationIssue],
    detected_format: str,
) -> ParsedDataset:
    issues = issues + validate_dataset_rows(raw_rows)
    normalized = [normalize_dataset_row(r, i) for i, r in enumerate(raw_rows)]
    return ParsedDataset(
        rows=normalized,
        row_count=len(normalized),
        issues=issues,
        detected_format=detected_format,
        preview_rows=normalized[:PREVIEW_LIMIT],
    )


def parse_jsonl_dataset(file_bytes: bytes) -> ParsedDataset:
    """Parse a JSONL file. Invalid lines become validation errors."""
    text = _decode(file_bytes)
    raw_rows: list[dict[str, Any]] = []
    issues: list[DatasetValidationIssue] = []

    for line_no, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            issues.append(
                DatasetValidationIssue(
                    "error", f"Invalid JSON: {exc.msg}.", line_no, "(line)"
                )
            )
            continue
        if not isinstance(obj, dict):
            issues.append(
                DatasetValidationIssue(
                    "error", "Each JSONL line must be a JSON object.", line_no, "(line)"
                )
            )
            continue
        raw_rows.append(obj)

    return _finalize(raw_rows, issues, "jsonl")


def parse_csv_dataset(file_bytes: bytes) -> ParsedDataset:
    """Parse a CSV file. Requires an ``input`` column."""
    text = _decode(file_bytes)
    issues: list[DatasetValidationIssue] = []
    reader = csv.DictReader(io.StringIO(text))

    if reader.fieldnames is None or "input" not in [
        (f or "").strip() for f in reader.fieldnames
    ]:
        issues.append(
            DatasetValidationIssue("error", "CSV must contain an 'input' column.")
        )
        return ParsedDataset([], 0, issues, "csv", [])

    raw_rows: list[dict[str, Any]] = []
    for raw in reader:
        # Strip whitespace from keys; drop the DictReader None overflow key.
        row = {(k or "").strip(): v for k, v in raw.items() if k is not None}
        raw_rows.append(row)

    return _finalize(raw_rows, issues, "csv")


def _decode(file_bytes: bytes) -> str:
    if not file_bytes or not file_bytes.strip():
        return ""
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise DatasetParseError("Unable to decode file (unsupported text encoding).")


def parse_dataset(file_bytes: bytes, fmt: str) -> ParsedDataset:
    """Dispatch to the parser for ``fmt`` ('jsonl' or 'csv')."""
    if fmt == "jsonl":
        return parse_jsonl_dataset(file_bytes)
    if fmt == "csv":
        return parse_csv_dataset(file_bytes)
    raise DatasetParseError(f"Unsupported format: {fmt}")
