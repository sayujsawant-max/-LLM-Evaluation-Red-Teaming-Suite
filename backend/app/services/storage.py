"""Object storage for dataset files (and later, reports).

Phase 3 implements a **local filesystem** backend rooted at ``settings.STORAGE_DIR``.
The interface is intentionally small so a Supabase Storage / S3 implementation can
replace it later without touching callers.

Files are stored under deterministic, UUID-based paths::

    {STORAGE_DIR}/datasets/{org_id}/{dataset_id}/original.{ext}

``storage_path`` values persisted in the database are POSIX-style paths relative
to the storage root. All reads/deletes are confined to the root to prevent path
traversal.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from app.config import settings

ALLOWED_EXTENSIONS = {".jsonl", ".csv"}


class StorageError(Exception):
    """Raised on invalid paths or storage I/O problems."""


def _root() -> Path:
    return Path(settings.STORAGE_DIR).resolve()


def _safe_ext(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise StorageError(f"Unsupported file extension: {ext or '(none)'}")
    return ext


def _resolve(storage_path: str) -> Path:
    """Resolve a relative storage path, guarding against traversal."""
    root = _root()
    full = (root / storage_path).resolve()
    if root != full and root not in full.parents:
        raise StorageError("Resolved path escapes the storage root.")
    return full


def save_dataset_file(
    org_id: uuid.UUID, dataset_id: uuid.UUID, filename: str, file_bytes: bytes
) -> str:
    """Persist the original upload and return its relative storage path."""
    ext = _safe_ext(filename)
    rel = f"datasets/{org_id}/{dataset_id}/original{ext}"
    full = _resolve(rel)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_bytes(file_bytes)
    return rel


def read_dataset_file(storage_path: str) -> bytes:
    full = _resolve(storage_path)
    if not full.is_file():
        raise StorageError(f"Stored file not found: {storage_path}")
    return full.read_bytes()


def delete_dataset_file(storage_path: str) -> None:
    """Delete the stored file and prune now-empty parent directories."""
    full = _resolve(storage_path)
    if full.is_file():
        full.unlink()
    # Best-effort cleanup of the dataset's directory tree.
    parent = full.parent
    root = _root()
    while parent != root and parent.is_dir() and not any(parent.iterdir()):
        parent.rmdir()
        parent = parent.parent
