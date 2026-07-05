-- ==========================================================
-- DataGuard AI — Database DDL (PostgreSQL)
-- Mirrors backend/models/models.py. SQLAlchemy's init_db() can create
-- these automatically, but this script is provided for manual setup,
-- code review, and for anyone connecting Power BI directly to the DB.
-- ==========================================================

CREATE TABLE IF NOT EXISTS uploaded_files (
    id              SERIAL PRIMARY KEY,
    filename        VARCHAR(255) NOT NULL,
    stored_path     VARCHAR(500) NOT NULL,
    file_type       VARCHAR(10)  NOT NULL,
    row_count       INTEGER DEFAULT 0,
    column_count    INTEGER DEFAULT 0,
    uploaded_at     TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_uploaded_files_uploaded_at ON uploaded_files (uploaded_at);


CREATE TABLE IF NOT EXISTS etl_runs (
    id                          SERIAL PRIMARY KEY,
    run_id                      VARCHAR(50) UNIQUE NOT NULL,
    uploaded_file_id            INTEGER NOT NULL REFERENCES uploaded_files(id) ON DELETE CASCADE,
    status                      VARCHAR(20) DEFAULT 'pending',
    rows_in                     INTEGER DEFAULT 0,
    rows_out                    INTEGER DEFAULT 0,
    rows_dropped                INTEGER DEFAULT 0,
    quality_score               FLOAT,
    started_at                  TIMESTAMP DEFAULT NOW(),
    finished_at                 TIMESTAMP,
    processing_time_seconds     FLOAT,
    error_message               TEXT
);
CREATE INDEX IF NOT EXISTS idx_etl_runs_file_id ON etl_runs (uploaded_file_id);
CREATE INDEX IF NOT EXISTS idx_etl_runs_status ON etl_runs (status);
CREATE INDEX IF NOT EXISTS idx_etl_runs_started_at ON etl_runs (started_at);


CREATE TABLE IF NOT EXISTS dataset_records (
    id              SERIAL PRIMARY KEY,
    etl_run_id      INTEGER NOT NULL REFERENCES etl_runs(id) ON DELETE CASCADE,
    row_index       INTEGER NOT NULL,
    data            JSONB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_dataset_records_run_id ON dataset_records (etl_run_id);
CREATE INDEX IF NOT EXISTS idx_dataset_records_data_gin ON dataset_records USING GIN (data);


CREATE TABLE IF NOT EXISTS validation_results (
    id              SERIAL PRIMARY KEY,
    etl_run_id      INTEGER NOT NULL REFERENCES etl_runs(id) ON DELETE CASCADE,
    check_name      VARCHAR(100) NOT NULL,
    column_name     VARCHAR(100),
    severity        VARCHAR(20) DEFAULT 'warning',
    affected_rows   INTEGER DEFAULT 0,
    details         TEXT,
    created_at      TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_validation_results_run_id ON validation_results (etl_run_id);
CREATE INDEX IF NOT EXISTS idx_validation_results_check_name ON validation_results (check_name);
CREATE INDEX IF NOT EXISTS idx_validation_results_column_name ON validation_results (column_name);


CREATE TABLE IF NOT EXISTS quality_metrics (
    id              SERIAL PRIMARY KEY,
    etl_run_id      INTEGER NOT NULL REFERENCES etl_runs(id) ON DELETE CASCADE,
    metric_name     VARCHAR(100) NOT NULL,
    metric_value    FLOAT NOT NULL,
    created_at      TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_quality_metrics_run_id ON quality_metrics (etl_run_id);
CREATE INDEX IF NOT EXISTS idx_quality_metrics_name ON quality_metrics (metric_name);
CREATE INDEX IF NOT EXISTS idx_quality_metrics_created_at ON quality_metrics (created_at);
