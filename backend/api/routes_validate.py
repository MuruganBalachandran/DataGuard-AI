"""
POST /validate — runs the validation engine against the RAW uploaded file
(pre-ETL) so a user can preview data quality before running the full pipeline.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.schemas.schemas import ValidationCheckResult, ValidationReportResponse
from backend.services.validation_service import ValidationServiceError, validate_uploaded_file

router = APIRouter(tags=["Validation"])


@router.post("/validate", response_model=ValidationReportResponse)
def validate_dataset(file_id: int, db: Session = Depends(get_db)):
    try:
        report = validate_uploaded_file(db, file_id)
    except ValidationServiceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    checks = [
        ValidationCheckResult(
            check_name=f["check_name"],
            column_name=f["column_name"],
            severity=f["severity"],
            affected_rows=f["affected_rows"],
            details=f["details"],
        )
        for f in report["findings"]
    ]

    return ValidationReportResponse(
        run_id="pre_etl_preview",
        file_id=file_id,
        total_rows=report["total_rows"],
        total_columns=report["total_columns"],
        quality_score=report["quality_score"],
        checks=checks,
        generated_at=datetime.utcnow(),
    )
