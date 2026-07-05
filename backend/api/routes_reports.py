"""
GET /quality-report  — full validation report for a given ETL run (from persisted DB rows)
GET /metrics         — quality metrics for a run (for charts / Power BI)
GET /datasets        — list of all uploaded files
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.models.models import ETLRun, QualityMetric, UploadedFile, ValidationResult
from backend.schemas.schemas import (
    DatasetListItem,
    QualityMetricResponse,
    ValidationCheckResult,
    ValidationReportResponse,
)

router = APIRouter(tags=["Reports"])


@router.get("/quality-report", response_model=ValidationReportResponse)
def quality_report(run_id: str, db: Session = Depends(get_db)):
    run = db.query(ETLRun).filter(ETLRun.run_id == run_id).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"ETL run '{run_id}' not found")

    results = db.query(ValidationResult).filter(ValidationResult.etl_run_id == run.id).all()
    checks = [
        ValidationCheckResult(
            check_name=r.check_name,
            column_name=r.column_name,
            severity=r.severity,
            affected_rows=r.affected_rows,
            details=r.details,
        )
        for r in results
    ]

    return ValidationReportResponse(
        run_id=run.run_id,
        file_id=run.uploaded_file_id,
        total_rows=run.rows_out,
        total_columns=run.uploaded_file.column_count if run.uploaded_file else 0,
        quality_score=run.quality_score or 0.0,
        checks=checks,
        generated_at=datetime.utcnow(),
    )


@router.get("/metrics", response_model=list[QualityMetricResponse])
def get_metrics(run_id: str, db: Session = Depends(get_db)):
    run = db.query(ETLRun).filter(ETLRun.run_id == run_id).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"ETL run '{run_id}' not found")

    metrics = db.query(QualityMetric).filter(QualityMetric.etl_run_id == run.id).all()
    return [QualityMetricResponse(metric_name=m.metric_name, metric_value=m.metric_value) for m in metrics]


@router.get("/datasets", response_model=list[DatasetListItem])
def list_datasets(db: Session = Depends(get_db)):
    files = db.query(UploadedFile).order_by(UploadedFile.uploaded_at.desc()).all()
    return [
        DatasetListItem(
            file_id=f.id,
            filename=f.filename,
            file_type=f.file_type,
            row_count=f.row_count,
            column_count=f.column_count,
            uploaded_at=f.uploaded_at,
        )
        for f in files
    ]
