"""Local storage for generated report files (Phase 11).

Files live under ``{STORAGE_DIR}/reports/{org_id}/{report_id}/{filename}``.
``storage_path`` values persisted in the DB are POSIX-style paths relative to
the storage root. All reads/deletes are confined to the root to prevent path
traversal. Raw filesystem paths are never exposed through the API.
"""

from __future__ import annotations

import re
import secrets
import uuid
from pathlib import Path

from app.config import settings

# Extensions we are willing to write/read for reports.
ALLOWED_EXTENSIONS = {".json", ".csv", ".html", ".pdf", ".md"}


class ReportStorageError(Exception):
    """Raised on invalid paths or storage I/O problems."""


def _root() -> Path:
    return (Path(settings.STORAGE_DIR) / "reports").resolve()


def _resolve(storage_path: str) -> Path:
    """Resolve a relative storage path, guarding against traversal.

    ``storage_path`` is relative to ``STORAGE_DIR`` (it includes the leading
    ``reports/`` segment), matching the dataset storage convention.
    """
    base = Path(settings.STORAGE_DIR).resolve()
    full = (base / storage_path).resolve()
    if base != full and base not in full.parents:
        raise ReportStorageError("Resolved path escapes the storage root.")
    return full


def safe_report_filename(title: str, fmt: str) -> str:
    """Build a safe, human-friendly filename for a rendered report."""
    ext = f".{fmt.lower()}"
    if ext not in ALLOWED_EXTENSIONS:
        raise ReportStorageError(f"Unsupported report format: {fmt}")
    slug = re.sub(r"[^a-z0-9]+", "-", (title or "report").lower()).strip("-")
    slug = slug[:60] or "report"
    return f"{slug}{ext}"


def save_report_file(
    org_id: uuid.UUID, report_id: uuid.UUID, filename: str, content_bytes: bytes
) -> str:
    """Persist a rendered report file and return its relative storage path."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ReportStorageError(f"Unsupported report file extension: {ext or '(none)'}")
    # Strip any directory components from the supplied filename.
    safe_name = Path(filename).name
    rel = f"reports/{org_id}/{report_id}/{safe_name}"
    full = _resolve(rel)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_bytes(content_bytes)
    return rel


def read_report_file(storage_path: str) -> bytes:
    full = _resolve(storage_path)
    if not full.is_file():
        raise ReportStorageError(f"Stored report file not found: {storage_path}")
    return full.read_bytes()


def delete_report_files(storage_paths: dict[str, str]) -> None:
    """Delete all files for a report and prune now-empty parent directories."""
    base = Path(settings.STORAGE_DIR).resolve()
    parents: set[Path] = set()
    for storage_path in (storage_paths or {}).values():
        try:
            full = _resolve(storage_path)
        except ReportStorageError:
            continue
        if full.is_file():
            full.unlink()
            parents.add(full.parent)
    # Best-effort cleanup of now-empty report directories.
    for parent in parents:
        p = parent
        while p != base and p.is_dir() and not any(p.iterdir()):
            p.rmdir()
            p = p.parent


def generate_share_token() -> str:
    """Return a random, unguessable URL-safe share token."""
    return secrets.token_urlsafe(32)
