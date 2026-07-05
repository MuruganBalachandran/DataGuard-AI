"""
ETL orchestration service.

Ties together extract -> transform -> validate -> load, and persists the run's
lifecycle (status, timing, row counts, quality score) into the etl_runs table.
This is the single place that owns "what happens when a user clicks Run ETL" —
API routes stay thin and just call into here.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from backend.etl.extract import extract_dataframe
from backend.etl.load import load_dataframe
from backend.etl.transform import run_transform_pipeline
from backend.models.models import ETLRun, QualityMetric, UploadedFile, ValidationResult
from backend.utils.helpers import generate_run_id, timed_operation
from backend.utils.logger import get_logger
from backend.validators.data_validator import build_validation_report

logger = get_logger(__name__)


class ETLServiceError(Exception):
    pass


def run_etl_pipeline(db: Session, file_id: int) -> ETLRun:
    """
    Executes the full ETL + validation pipeline for a previously uploaded file.
    Returns the persisted ETLRun row (with status='success' or 'failed').
    """
    uploaded_file = db.query(UploadedFile).filter(UploadedFile.id == file_id).first()
    if uploaded_file is None:
        raise ETLServiceError(f"Uploaded file with id={file_id} not found")

    run = ETLRun(
        run_id=generate_run_id(),
        uploaded_file_id=file_id,
        status="running",
        started_at=datetime.utcnow(),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    logger.info(f"Starting ETL run {run.run_id} for file_id={file_id}")

    try:
        with timed_operation() as timer:
            # --- Extract ---
            df = extract_dataframe(uploaded_file.stored_path)
            rows_in = len(df)

            # --- Transform ---
            clean_df, transform_log = run_transform_pipeline(df)
            rows_out = len(clean_df)

            # --- Validate (on cleaned data) ---
            report = build_validation_report(clean_df)

            # --- Load ---
            load_dataframe(db, run.id, clean_df)

            # Persist validation findings
            for finding in report["findings"]:
                db.add(
                    ValidationResult(
                        etl_run_id=run.id,
                        check_name=finding["check_name"],
                        column_name=finding["column_name"],
                        severity=finding["severity"],
                        affected_rows=finding["affected_rows"],
                        details=finding["details"],
                    )
                )

            # Persist headline metrics for Power BI trending
            metric_rows = [
                QualityMetric(etl_run_id=run.id, metric_name="quality_score", metric_value=report["quality_score"]),
                QualityMetric(etl_run_id=run.id, metric_name="total_rows", metric_value=report["total_rows"]),
                QualityMetric(etl_run_id=run.id, metric_name="total_columns", metric_value=report["total_columns"]),
                QualityMetric(etl_run_id=run.id, metric_name="rows_dropped", metric_value=rows_in - rows_out),
                QualityMetric(etl_run_id=run.id, metric_name="finding_count", metric_value=len(report["findings"])),
            ]
            db.add_all(metric_rows)

        run.status = "success"
        run.rows_in = rows_in
        run.rows_out = rows_out
        run.rows_dropped = rows_in - rows_out
        run.quality_score = report["quality_score"]
        run.processing_time_seconds = timer["elapsed_seconds"]
        run.finished_at = datetime.utcnow()

        db.commit()
        logger.info(
            f"ETL run {run.run_id} succeeded: rows_in={rows_in}, rows_out={rows_out}, "
            f"quality_score={report['quality_score']}, time={timer['elapsed_seconds']}s"
        )

    except Exception as exc:
        db.rollback()
        run.status = "failed"
        run.error_message = str(exc)
        run.finished_at = datetime.utcnow()
        db.commit()
        logger.error(f"ETL run {run.run_id} failed: {exc}")
        raise ETLServiceError(str(exc)) from exc

    db.refresh(run)
    return run
