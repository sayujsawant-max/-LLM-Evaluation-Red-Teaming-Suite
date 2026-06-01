"""Dataset management: upload, validate, list, preview, version, delete.

Phase 3 stores the original uploaded file via the local storage service and
persists parsed rows in ``dataset_rows``. The eval engine that consumes these
datasets arrives in Phase 4; synthetic generation is Phase 10.
"""

from __future__ import annotations

import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_default_org
from app.errors import EvalForgeError, NotFoundError
from app.models import Dataset, DatasetRow, Organization
from app.schemas.datasets import (
    DatasetListResponse,
    DatasetResponse,
    DatasetRowResponse,
    DatasetRowsResponse,
    DatasetUpdate,
    DatasetUploadResponse,
    DatasetValidationResponse,
    DatasetVersionCreate,
)
from app.services import dataset_parser, storage
from app.services.dataset_parser import ParsedDataset

router = APIRouter(prefix="/datasets", tags=["datasets"])

EXT_TO_FORMAT = {".jsonl": "jsonl", ".csv": "csv"}


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _validation_response(parsed: ParsedDataset) -> DatasetValidationResponse:
    errors = sum(1 for i in parsed.issues if i.severity == "error")
    warnings = sum(1 for i in parsed.issues if i.severity == "warning")
    return DatasetValidationResponse(
        valid=errors == 0,
        detected_format=parsed.detected_format,
        row_count=parsed.row_count,
        error_count=errors,
        warning_count=warnings,
        issues=[i.as_dict() for i in parsed.issues],
        preview_rows=parsed.preview_rows,
    )


def _row_response(row: DatasetRow) -> DatasetRowResponse:
    return DatasetRowResponse(
        id=row.id,
        dataset_id=row.dataset_id,
        row_index=row.row_index,
        input=row.input,
        context=row.context,
        expected_output=row.expected_output,
        metadata=row.meta or {},
        created_at=row.created_at,
    )


def _detect_format(filename: str | None) -> str:
    ext = (
        ("." + filename.rsplit(".", 1)[-1].lower())
        if filename and "." in filename
        else ""
    )
    fmt = EXT_TO_FORMAT.get(ext)
    if fmt is None:
        raise EvalForgeError(
            "Unsupported file type. Upload a .jsonl or .csv file.",
            code="unsupported_format",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return fmt


async def _parse_upload(file: UploadFile) -> ParsedDataset:
    fmt = _detect_format(file.filename)
    file_bytes = await file.read()
    try:
        return dataset_parser.parse_dataset(file_bytes, fmt)
    except dataset_parser.DatasetParseError as exc:
        raise EvalForgeError(
            str(exc), code="dataset_parse_error", status_code=400
        ) from exc


async def _get_owned(
    dataset_id: uuid.UUID, db: AsyncSession, org: Organization
) -> Dataset:
    ds = await db.scalar(
        select(Dataset).where(Dataset.id == dataset_id, Dataset.org_id == org.id)
    )
    if ds is None:
        raise NotFoundError("Dataset not found.")
    return ds


# --------------------------------------------------------------------------- #
# Endpoints
# --------------------------------------------------------------------------- #
@router.get("", response_model=DatasetListResponse, summary="List datasets")
async def list_datasets(
    domain: str | None = None,
    format: str | None = None,
    is_synthetic: bool | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> DatasetListResponse:
    query = select(Dataset).where(Dataset.org_id == org.id)
    if domain:
        query = query.where(Dataset.domain == domain)
    if format:
        query = query.where(Dataset.format == format)
    if is_synthetic is not None:
        query = query.where(Dataset.is_synthetic.is_(is_synthetic))
    if search:
        like = f"%{search}%"
        query = query.where(Dataset.name.ilike(like) | Dataset.description.ilike(like))
    rows = (await db.scalars(query.order_by(Dataset.created_at.desc()))).all()
    items = [DatasetResponse.model_validate(r) for r in rows]
    return DatasetListResponse(items=items, total=len(items))


@router.post(
    "/validate",
    response_model=DatasetValidationResponse,
    summary="Validate + preview an upload without saving",
)
async def validate_dataset(
    file: UploadFile = File(...),
) -> DatasetValidationResponse:
    parsed = await _parse_upload(file)
    return _validation_response(parsed)


@router.post(
    "/upload",
    response_model=DatasetUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a dataset (JSONL or CSV)",
)
async def upload_dataset(
    file: UploadFile = File(...),
    name: str = Form(..., min_length=1),
    description: str | None = Form(None),
    domain: str | None = Form(None),
    tags: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> DatasetUploadResponse:
    parsed = await _parse_upload(file)
    validation = _validation_response(parsed)

    if not validation.valid:
        raise EvalForgeError(
            "Dataset failed validation; no data was saved.",
            code="dataset_validation_error",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=validation.model_dump(),
        )

    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else None

    dataset = Dataset(
        org_id=org.id,
        name=name,
        description=description,
        domain=domain,
        format=parsed.detected_format,
        version=1,
        row_count=parsed.row_count,
        tags=tag_list,
        is_synthetic=False,
    )
    db.add(dataset)
    await db.flush()  # assign dataset.id

    # Persist the original file, then the parsed rows.
    file_bytes = await _reread(file)
    dataset.storage_path = storage.save_dataset_file(
        org.id, dataset.id, file.filename or "original", file_bytes
    )
    db.add_all(
        DatasetRow(
            dataset_id=dataset.id,
            row_index=r["row_index"],
            input=r["input"],
            context=r["context"],
            expected_output=r["expected_output"],
            meta=r["metadata"],
        )
        for r in parsed.rows
    )
    await db.commit()
    await db.refresh(dataset)

    return DatasetUploadResponse(
        dataset=DatasetResponse.model_validate(dataset), validation=validation
    )


@router.get("/{dataset_id}", response_model=DatasetResponse, summary="Dataset detail")
async def get_dataset(
    dataset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> DatasetResponse:
    ds = await _get_owned(dataset_id, db, org)
    return DatasetResponse.model_validate(ds)


@router.get(
    "/{dataset_id}/rows",
    response_model=DatasetRowsResponse,
    summary="Paginated dataset rows",
)
async def get_dataset_rows(
    dataset_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    search: str | None = None,
    difficulty: str | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> DatasetRowsResponse:
    await _get_owned(dataset_id, db, org)

    base = select(DatasetRow).where(DatasetRow.dataset_id == dataset_id)
    if search:
        base = base.where(DatasetRow.input.ilike(f"%{search}%"))
    base = base.order_by(DatasetRow.row_index)

    if difficulty:
        # JSON difficulty filtering is dialect-specific; filter in Python.
        all_rows = (await db.scalars(base)).all()
        filtered = [r for r in all_rows if (r.meta or {}).get("difficulty") == difficulty]
        total = len(filtered)
        page = filtered[offset : offset + limit]
    else:
        total = await db.scalar(select(func.count()).select_from(base.subquery()))
        page = (await db.scalars(base.limit(limit).offset(offset))).all()

    return DatasetRowsResponse(
        items=[_row_response(r) for r in page],
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.put(
    "/{dataset_id}", response_model=DatasetResponse, summary="Update dataset metadata"
)
async def update_dataset(
    dataset_id: uuid.UUID,
    payload: DatasetUpdate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> DatasetResponse:
    ds = await _get_owned(dataset_id, db, org)
    data = payload.model_dump(exclude_unset=True)
    for field_name in ("name", "description", "domain", "tags"):
        if field_name in data:
            setattr(ds, field_name, data[field_name])
    await db.commit()
    await db.refresh(ds)
    return DatasetResponse.model_validate(ds)


@router.delete(
    "/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a dataset (rows + stored file)",
)
async def delete_dataset(
    dataset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> Response:
    ds = await _get_owned(dataset_id, db, org)
    stored = ds.storage_path
    await db.delete(ds)  # cascades to dataset_rows
    await db.commit()
    if stored:
        try:
            storage.delete_dataset_file(stored)
        except storage.StorageError:
            pass  # file already gone — deletion is best-effort
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{dataset_id}/version",
    response_model=DatasetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new version (fork) of a dataset",
)
async def create_dataset_version(
    dataset_id: uuid.UUID,
    payload: DatasetVersionCreate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> DatasetResponse:
    parent = await _get_owned(dataset_id, db, org)
    rows = (
        await db.scalars(
            select(DatasetRow)
            .where(DatasetRow.dataset_id == parent.id)
            .order_by(DatasetRow.row_index)
        )
    ).all()

    new_version = (parent.version or 1) + 1
    fork = Dataset(
        org_id=org.id,
        name=payload.name or f"{parent.name} (v{new_version})",
        description=payload.description or parent.description,
        domain=parent.domain,
        format=parent.format,
        version=new_version,
        row_count=parent.row_count,
        tags=list(parent.tags) if parent.tags else None,
        is_synthetic=parent.is_synthetic,
        parent_id=parent.id,
    )
    db.add(fork)
    await db.flush()

    # Copy the stored original file if present.
    if parent.storage_path:
        try:
            file_bytes = storage.read_dataset_file(parent.storage_path)
            ext = "." + parent.format
            fork.storage_path = storage.save_dataset_file(
                org.id, fork.id, f"original{ext}", file_bytes
            )
        except storage.StorageError:
            fork.storage_path = None

    db.add_all(
        DatasetRow(
            dataset_id=fork.id,
            row_index=r.row_index,
            input=r.input,
            context=r.context,
            expected_output=r.expected_output,
            meta=dict(r.meta or {}),
        )
        for r in rows
    )
    await db.commit()
    await db.refresh(fork)
    return DatasetResponse.model_validate(fork)


async def _reread(file: UploadFile) -> bytes:
    """Re-read the uploaded file from the start (it was consumed during parsing)."""
    await file.seek(0)
    return await file.read()
