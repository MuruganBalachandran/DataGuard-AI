# Power BI Dashboard — Setup Guide

DataGuard AI stores everything relational (runs, validation results, metrics)
in PostgreSQL, so Power BI can connect directly — no export step needed.

## 1. Connect Power BI to PostgreSQL

1. Power BI Desktop → **Get Data** → **PostgreSQL database**
2. Enter server (`localhost`) and database (`dataguard`)
3. Use **Import** mode for a portfolio project (simpler, no live DB dependency at demo time)
4. Select these tables/views:
   - `uploaded_files`
   - `etl_runs`
   - `validation_results`
   - `quality_metrics`

Alternatively, run the queries in `sql/analytics_queries.sql` directly as
Power BI "Advanced Editor" SQL sources if you want pre-aggregated tables
instead of raw ones.

## 2. Recommended Dashboard Pages

| Page | Visuals | Source |
|---|---|---|
| **Overview** | KPI cards: total files, total runs, avg quality score, last run time | `etl_runs`, `uploaded_files` |
| **Data Quality Score** | Gauge/KPI for latest score per file; score distribution histogram | `etl_runs` |
| **Validation Errors** | Bar chart: top `check_name` by `affected_rows`; table of findings by severity | `validation_results` |
| **ETL Runs** | Table: run history with status, timing, rows in/out | `etl_runs` |
| **Quality Trends** | Line chart: `quality_score` over `started_at`, per file | `etl_runs` (query 4 in analytics_queries.sql for rolling average) |
| **Missing Values** | Bar chart: `column_name` vs `affected_rows` filtered to `check_name = 'missing_values'` | `validation_results` |
| **Duplicate Records** | Card: count of `check_name = 'duplicate_rows'` findings over time | `validation_results` |
| **Processing Time** | Line/bar: `processing_time_seconds` per run | `etl_runs` |

## 3. Suggested KPIs (DAX measures)

```
Avg Quality Score = AVERAGE(etl_runs[quality_score])

Total Critical Issues =
CALCULATE(
    COUNT(validation_results[id]),
    validation_results[severity] = "critical"
)

Success Rate =
DIVIDE(
    CALCULATE(COUNT(etl_runs[id]), etl_runs[status] = "success"),
    COUNT(etl_runs[id])
)
```

## 4. Screenshots

Add exported `.png` screenshots of your finished dashboard pages here
(`powerbi/screenshots/`) before linking them in the main README — this is
what most reviewers actually look at first.
