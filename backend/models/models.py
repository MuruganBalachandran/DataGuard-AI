"""
Normalized relational schema for DataGuard AI.

Tables:
    uploaded_files      -> one row per file a user uploads
    etl_runs            -> one row per ETL execution against a file
    dataset_records     -> cleaned data stored as JSON rows (schema-agnostic, since uploaded
                            datasets can have arbitrary columns)
    validation_results  -> one row per validation check performed in a run
    quality_metrics     -> one row per numeric metric captured for a run (for trending in Power BI)

Design notes:
    - Every child table has a FK back to etl_runs (or uploaded_files) with an index,
      since the API's read endpoints filter by these constantly.
    - dataset_records stores row-level data as JSON rather than truly dynamic columns.
      This is a deliberate trade-off: it keeps the schema stable while still letting us
      accept arbitrary uploaded datasets, at the cost of not being able to do native SQL
      filtering on arbitrary business columns (acceptable for a data-quality tool where
      the row payload itself is opaque, but validation_results/quality_metrics are fully
      relational and are what the SQL/Power BI layer actually reports on).
"""

from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.database.connection import Base


class UploadedFile(Base):
    __tablename__ = "uploaded_files"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    stored_path = Column(String(500), nullable=False)
    file_type = Column(String(10), nullable=False)  # csv / xlsx
    row_count = Column(Integer, default=0)
    column_count = Column(Integer, default=0)
    uploaded_at = Column(DateTime, default=datetime.utcnow, index=True)

    etl_runs = relationship("ETLRun", back_populates="uploaded_file", cascade="all, delete-orphan")


class ETLRun(Base):
    __tablename__ = "etl_runs"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(50), unique=True, nullable=False, index=True)
    uploaded_file_id = Column(Integer, ForeignKey("uploaded_files.id"), nullable=False, index=True)

    status = Column(String(20), default="pending", index=True)  # pending / running / success / failed
    rows_in = Column(Integer, default=0)
    rows_out = Column(Integer, default=0)
    rows_dropped = Column(Integer, default=0)
    quality_score = Column(Float, nullable=True)

    started_at = Column(DateTime, default=datetime.utcnow, index=True)
    finished_at = Column(DateTime, nullable=True)
    processing_time_seconds = Column(Float, nullable=True)
    error_message = Column(Text, nullable=True)

    uploaded_file = relationship("UploadedFile", back_populates="etl_runs")
    records = relationship("DatasetRecord", back_populates="etl_run", cascade="all, delete-orphan")
    validation_results = relationship(
        "ValidationResult", back_populates="etl_run", cascade="all, delete-orphan"
    )
    quality_metrics = relationship(
        "QualityMetric", back_populates="etl_run", cascade="all, delete-orphan"
    )


class DatasetRecord(Base):
    __tablename__ = "dataset_records"

    id = Column(Integer, primary_key=True, index=True)
    etl_run_id = Column(Integer, ForeignKey("etl_runs.id"), nullable=False, index=True)
    row_index = Column(Integer, nullable=False)
    data = Column(JSON, nullable=False)  # cleaned row, stored as key-value JSON

    etl_run = relationship("ETLRun", back_populates="records")


class ValidationResult(Base):
    __tablename__ = "validation_results"

    id = Column(Integer, primary_key=True, index=True)
    etl_run_id = Column(Integer, ForeignKey("etl_runs.id"), nullable=False, index=True)

    check_name = Column(String(100), nullable=False, index=True)  # e.g. "invalid_email"
    column_name = Column(String(100), nullable=True, index=True)
    severity = Column(String(20), default="warning")  # info / warning / critical
    affected_rows = Column(Integer, default=0)
    details = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    etl_run = relationship("ETLRun", back_populates="validation_results")


class QualityMetric(Base):
    __tablename__ = "quality_metrics"

    id = Column(Integer, primary_key=True, index=True)
    etl_run_id = Column(Integer, ForeignKey("etl_runs.id"), nullable=False, index=True)

    metric_name = Column(String(100), nullable=False, index=True)  # e.g. "missing_values_pct"
    metric_value = Column(Float, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    etl_run = relationship("ETLRun", back_populates="quality_metrics")
