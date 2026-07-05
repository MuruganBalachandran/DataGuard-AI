"""
Standalone validation service.

Used by POST /validate to let a user check data quality on the RAW uploaded
file before committing to a full ETL run. This is intentionally read-only —
nothing is written to the database here. The full run_etl_pipeline() (in
etl_service.py) re-validates the CLEANED data and persists those results,
since "quality after cleaning" is what actually gets tracked over time.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.etl.extract import extract_dataframe
from backend.models.models import UploadedFile
from backend.validators.data_validator import build_validation_report


class ValidationServiceError(Exception):
    pass


def validate_uploaded_file(db: Session, file_id: int) -> dict:
    uploaded_file = db.query(UploadedFile).filter(UploadedFile.id == file_id).first()
    if uploaded_file is None:
        raise ValidationServiceError(f"Uploaded file with id={file_id} not found")

    df = extract_dataframe(uploaded_file.stored_path)
    report = build_validation_report(df)
    report["file_id"] = file_id
    return report
