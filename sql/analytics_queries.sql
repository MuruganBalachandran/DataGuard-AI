-- ==========================================================
-- DataGuard AI — Reusable Analytics Queries
-- These power the Power BI dashboard and the /quality-report, /metrics
-- endpoints' underlying logic. Grouped by purpose; each is standalone.
-- ==========================================================


-- 1) TOP VALIDATION ERRORS (across all runs) -----------------------------
-- Uses GROUP BY + HAVING to surface the most frequent, highest-impact checks.
SELECT
    vr.check_name,
    vr.severity,
    COUNT(*)                    AS times_flagged,
    SUM(vr.affected_rows)       AS total_affected_rows
FROM validation_results vr
GROUP BY vr.check_name, vr.severity
HAVING SUM(vr.affected_rows) > 0
ORDER BY total_affected_rows DESC
LIMIT 20;


-- 2) MOST COMMON INVALID COLUMNS -----------------------------------------
-- Which columns get flagged most often, regardless of check type.
SELECT
    vr.column_name,
    COUNT(*)                AS issue_count,
    COUNT(DISTINCT vr.check_name) AS distinct_check_types,
    SUM(vr.affected_rows)   AS total_affected_rows
FROM validation_results vr
WHERE vr.column_name IS NOT NULL
GROUP BY vr.column_name
ORDER BY total_affected_rows DESC
LIMIT 20;


-- 3) LATEST RUN PER UPLOADED FILE (Window Function) -----------------------
-- ROW_NUMBER() partitioned by file to get each file's most recent run,
-- useful for a "current data quality status" dashboard tile.
WITH ranked_runs AS (
    SELECT
        er.*,
        ROW_NUMBER() OVER (PARTITION BY er.uploaded_file_id ORDER BY er.started_at DESC) AS rn
    FROM etl_runs er
)
SELECT
    uf.filename,
    rr.run_id,
    rr.status,
    rr.quality_score,
    rr.rows_out,
    rr.started_at
FROM ranked_runs rr
JOIN uploaded_files uf ON uf.id = rr.uploaded_file_id
WHERE rr.rn = 1
ORDER BY rr.started_at DESC;


-- 4) QUALITY SCORE TREND (Window Function: moving average) ----------------
-- Rolling 3-run average quality score per file, to smooth noise in Power BI trend lines.
SELECT
    uf.filename,
    er.run_id,
    er.started_at,
    er.quality_score,
    AVG(er.quality_score) OVER (
        PARTITION BY er.uploaded_file_id
        ORDER BY er.started_at
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rolling_avg_quality_score
FROM etl_runs er
JOIN uploaded_files uf ON uf.id = er.uploaded_file_id
WHERE er.status = 'success'
ORDER BY uf.filename, er.started_at;


-- 5) ETL RUN HISTORY WITH FILE CONTEXT (JOIN) -----------------------------
SELECT
    er.run_id,
    uf.filename,
    uf.file_type,
    er.status,
    er.rows_in,
    er.rows_out,
    er.rows_dropped,
    er.quality_score,
    er.processing_time_seconds,
    er.started_at,
    er.finished_at
FROM etl_runs er
JOIN uploaded_files uf ON uf.id = er.uploaded_file_id
ORDER BY er.started_at DESC
LIMIT 100;


-- 6) SUMMARY STATISTICS PER RUN (CTE + Subquery) --------------------------
WITH run_findings AS (
    SELECT
        etl_run_id,
        COUNT(*)                                          AS finding_count,
        SUM(CASE WHEN severity = 'critical' THEN 1 ELSE 0 END) AS critical_count,
        SUM(CASE WHEN severity = 'warning'  THEN 1 ELSE 0 END) AS warning_count,
        SUM(CASE WHEN severity = 'info'     THEN 1 ELSE 0 END) AS info_count
    FROM validation_results
    GROUP BY etl_run_id
)
SELECT
    er.run_id,
    er.quality_score,
    er.rows_out,
    rf.finding_count,
    rf.critical_count,
    rf.warning_count,
    rf.info_count,
    -- Subquery: percentage of all-time runs this run outperforms
    (
        SELECT ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM etl_runs WHERE quality_score IS NOT NULL), 2)
        FROM etl_runs er2
        WHERE er2.quality_score IS NOT NULL AND er2.quality_score < er.quality_score
    ) AS percentile_rank
FROM etl_runs er
LEFT JOIN run_findings rf ON rf.etl_run_id = er.id
WHERE er.status = 'success'
ORDER BY er.started_at DESC;


-- 7) DUPLICATE / NULL-HEAVY ROWS (JSONB query on dataset_records) ---------
-- Rows in the cleaned dataset that still contain at least one NULL field,
-- inspected directly from the JSONB payload.
SELECT
    dr.etl_run_id,
    dr.row_index,
    dr.data
FROM dataset_records dr
WHERE EXISTS (
    SELECT 1
    FROM jsonb_each(dr.data) AS kv
    WHERE kv.value = 'null'::jsonb
)
LIMIT 100;


-- 8) QUALITY METRICS PIVOT FOR A SINGLE RUN (used by /metrics) ------------
SELECT
    qm.metric_name,
    qm.metric_value
FROM quality_metrics qm
JOIN etl_runs er ON er.id = qm.etl_run_id
WHERE er.run_id = :run_id   -- bind parameter, e.g. 'run_ab12cd34ef56'
ORDER BY qm.metric_name;


-- 9) FILES WITH DECLINING QUALITY (CTE + window function LAG) -------------
-- Flags files whose latest run scored lower than the run before it —
-- useful for a Power BI alert tile ("quality regression detected").
WITH scored_runs AS (
    SELECT
        uploaded_file_id,
        run_id,
        quality_score,
        started_at,
        LAG(quality_score) OVER (
            PARTITION BY uploaded_file_id ORDER BY started_at
        ) AS previous_score
    FROM etl_runs
    WHERE status = 'success'
)
SELECT
    uf.filename,
    sr.run_id,
    sr.previous_score,
    sr.quality_score,
    (sr.quality_score - sr.previous_score) AS score_change
FROM scored_runs sr
JOIN uploaded_files uf ON uf.id = sr.uploaded_file_id
WHERE sr.previous_score IS NOT NULL AND sr.quality_score < sr.previous_score
ORDER BY score_change ASC;
