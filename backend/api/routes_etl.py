"""
POST /etl/run — runs the full extract -> transform -> validate -> load pipeline
for a previously uploaded file, and optionally triggers the AI explanation.
GET /etl-history — lists past runs for dashboards / Power BI.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.models.models import ETLRun, ValidationResult
from backend.schemas.schemas import AIExplanationResponse, ETLRunRequest, ETLRunResponse
from backend.services.ai_service import generate_ai_explanation
from backend.services.etl_service import ETLServiceError, run_etl_pipeline
from backend.utils.helpers import utcnow

router = APIRouter(tags=["ETL"])


@router.post("/etl/run", response_model=ETLRunResponse)
def run_etl(request: ETLRunRequest, db: Session = Depends(get_db)):
    try:
        run = run_etl_pipeline(db, request.file_id)
    except ETLServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ETLRunResponse(
        run_id=run.run_id,
        file_id=run.uploaded_file_id,
        status=run.status,
        rows_in=run.rows_in,
        rows_out=run.rows_out,
        rows_dropped=run.rows_dropped,
        quality_score=run.quality_score,
        processing_time_seconds=run.processing_time_seconds,
        started_at=run.started_at,
        finished_at=run.finished_at,
    )


@router.get("/etl/{run_id}/ai-summary", response_model=AIExplanationResponse)
def get_ai_summary(run_id: str, db: Session = Depends(get_db)):
    run = db.query(ETLRun).filter(ETLRun.run_id == run_id).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"ETL run '{run_id}' not found")

    findings = db.query(ValidationResult).filter(ValidationResult.etl_run_id == run.id).all()
    findings_dicts = [
        {
            "check_name": f.check_name,
            "column_name": f.column_name,
            "severity": f.severity,
            "affected_rows": f.affected_rows,
            "details": f.details,
        }
        for f in findings
    ]

    explanation = generate_ai_explanation(
        total_rows=run.rows_out,
        total_columns=0,
        quality_score=run.quality_score or 0.0,
        findings=findings_dicts,
    )

    return AIExplanationResponse(run_id=run_id, explanation=explanation, generated_at=utcnow())


@router.get("/etl-history", response_model=list[ETLRunResponse])
def etl_history(limit: int = 50, db: Session = Depends(get_db)):
    runs = db.query(ETLRun).order_by(ETLRun.started_at.desc()).limit(limit).all()
    return [
        ETLRunResponse(
            run_id=r.run_id,
            file_id=r.uploaded_file_id,
            status=r.status,
            rows_in=r.rows_in,
            rows_out=r.rows_out,
            rows_dropped=r.rows_dropped,
            quality_score=r.quality_score,
            processing_time_seconds=r.processing_time_seconds,
            started_at=r.started_at,
            finished_at=r.finished_at,
        )
        for r in runs
    ]
