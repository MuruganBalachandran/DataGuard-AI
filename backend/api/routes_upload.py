"""
POST /upload — accepts a CSV/Excel file, stores it on disk, records metadata in
uploaded_files, and returns basic stats (row/column count) so the frontend can
immediately show a preview without a second round trip.
"""

import os
import uuid

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from backend.config.settings import settings
from backend.database.connection import get_db
from backend.etl.extract import ExtractError, extract_dataframe
from backend.models.models import UploadedFile
from backend.schemas.schemas import UploadResponse
from backend.utils.logger import get_logger

router = APIRouter(tags=["Upload"])
logger = get_logger(__name__)


@router.post("/upload", response_model=UploadResponse)
async def upload_dataset(file: UploadFile = File(...), db: Session = Depends(get_db)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {settings.ALLOWED_EXTENSIONS}",
        )

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = os.path.join(settings.UPLOAD_DIR, stored_name)

    contents = await file.read()
    size_mb = len(contents) / (1024 * 1024)
    if size_mb > settings.MAX_UPLOAD_SIZE_MB:
        raise HTTPException(status_code=400, detail=f"File exceeds max size of {settings.MAX_UPLOAD_SIZE_MB} MB")

    with open(stored_path, "wb") as f:
        f.write(contents)

    try:
        df = extract_dataframe(stored_path)
    except ExtractError as exc:
        os.remove(stored_path)
        raise HTTPException(status_code=400, detail=f"Could not parse uploaded file: {exc}") from exc

    record = UploadedFile(
        filename=file.filename,
        stored_path=stored_path,
        file_type=ext.lstrip("."),
        row_count=len(df),
        column_count=len(df.columns),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    logger.info(f"Uploaded file '{file.filename}' -> id={record.id} ({record.row_count} rows)")

    return UploadResponse(
        file_id=record.id,
        filename=record.filename,
        file_type=record.file_type,
        row_count=record.row_count,
        column_count=record.column_count,
        uploaded_at=record.uploaded_at,
    )
