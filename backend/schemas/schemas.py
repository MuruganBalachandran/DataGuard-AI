"""
Pydantic schemas for API request/response validation and serialization.
Kept separate from SQLAlchemy models so the API contract can evolve
independently of the DB schema.
"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


class UploadResponse(BaseModel):
    file_id: int
    filename: str
    file_type: str
    row_count: int
    column_count: int
    uploaded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ValidationCheckResult(BaseModel):
    check_name: str
    column_name: Optional[str] = None
    severity: str
    affected_rows: int
    details: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ValidationReportResponse(BaseModel):
    run_id: str
    file_id: int
    total_rows: int
    total_columns: int
    quality_score: float
    checks: list[ValidationCheckResult]
    generated_at: datetime


class ETLRunResponse(BaseModel):
    run_id: str
    file_id: int
    status: str
    rows_in: int
    rows_out: int
    rows_dropped: int
    quality_score: Optional[float]
    processing_time_seconds: Optional[float]
    started_at: datetime
    finished_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


class QualityMetricResponse(BaseModel):
    metric_name: str
    metric_value: float

    model_config = ConfigDict(from_attributes=True)


class AIExplanationResponse(BaseModel):
    run_id: str
    explanation: str
    generated_at: datetime


class ETLRunRequest(BaseModel):
    file_id: int
    apply_ai_summary: bool = True


class DatasetListItem(BaseModel):
    file_id: int
    filename: str
    file_type: str
    row_count: int
    column_count: int
    uploaded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ErrorResponse(BaseModel):
    detail: str
    context: Optional[dict[str, Any]] = None
