# DataGuard AI — Intelligent Data Quality & ETL Pipeline

An end-to-end data engineering tool that ingests raw datasets, runs them through
a real ETL pipeline, validates data quality against 10 automated checks, stores
clean data + metrics in PostgreSQL, and uses an LLM (Gemini) to explain data
quality issues in plain English — built as an internal enterprise tool, not a tutorial clone.
<img width="1380" height="653" alt="Screenshot 2026-07-05 162746" src="https://github.com/user-attachments/assets/d86465ae-edd4-4717-8383-9f79492bb804" />
<img width="1397" height="783" alt="Screenshot 2026-07-05 162600" src="https://github.com/user-attachments/assets/34183002-9570-425b-bcd2-24f8cca247a5" />
<img width="1892" height="893" alt="Screenshot 2026-07-05 163127" src="https://github.com/user-attachments/assets/8560aa34-ed32-4972-a32f-b129d8518269" />
<img width="827" height="328" alt="Screenshot 2026-07-05 163113" src="https://github.com/user-attachments/assets/c8c06793-d13b-4644-bfb6-74131d449399" />
<img width="1918" height="832" alt="Screenshot 2026-07-05 163034" src="https://github.com/user-attachments/assets/54d7ae72-1970-480f-805a-3ca0a01ffc02" />
<img width="1896" height="892" alt="Screenshot 2026-07-05 163015" src="https://github.com/user-attachments/assets/71e0c676-30f4-4190-beed-25a7aa7e22b6" />

## Why this project

Built to demonstrate the actual day-to-day skill set of a Data Engineer intern:
writing SQL that a BI tool will query, designing a normalized schema, building
resilient ETL that doesn't silently corrupt data, and knowing where an LLM is
useful (explaining findings) versus where it explicitly should **not** be used
(never for validation logic itself — validation stays deterministic and auditable).

## Architecture

```
Upload (CSV/XLSX) --> Extract --> Transform (clean) --> Validate (10 checks) --> Load (PostgreSQL)
                                                              |
                                                              v
                                                     Quality Score (0-100)
                                                              |
                                                              v
                                              AI Explanation (Gemini) <-- read-only, summarizes only
                                                              |
                                                              v
                                                    Power BI Dashboard
```

```
DataGuard-AI/
├── backend/
│   ├── api/            # FastAPI route handlers (thin — delegate to services)
│   ├── services/       # ETL orchestration, validation orchestration, AI explanation
│   ├── etl/             # extract.py / transform.py / load.py
│   ├── validators/      # rules.py (10 checks) + data_validator.py (scoring engine)
│   ├── database/        # SQLAlchemy engine/session + raw init_db.sql
│   ├── models/           # SQLAlchemy ORM models (normalized schema)
│   ├── schemas/          # Pydantic request/response contracts
│   ├── utils/            # logger, helper functions (regex validators, timing, etc.)
│   ├── config/           # settings.py (env-driven config)
│   └── main.py           # FastAPI app entrypoint
├── sql/
│   └── analytics_queries.sql   # JOINs, CTEs, window functions, subqueries
├── datasets/
│   └── sample_dataset.csv      # intentionally messy — for testing the pipeline
├── powerbi/
│   └── README_powerbi.md       # dashboard page layout + DAX measures
├── test_pipeline.py             # standalone smoke test (no DB/API needed)
├── .env.example
└── requirements.txt
```

## Database Schema

Five normalized tables (see `backend/models/models.py` and `backend/database/init_db.sql`):

| Table | Purpose |
|---|---|
| `uploaded_files` | One row per uploaded file |
| `etl_runs` | One row per pipeline execution — status, timing, row counts, quality score |
| `dataset_records` | Cleaned row data (JSONB), scoped to a run |
| `validation_results` | One row per validation finding (check, column, severity, affected rows) |
| `quality_metrics` | Headline numeric metrics per run, for Power BI trending |

All foreign keys are indexed; `etl_runs.status`, `validation_results.check_name`,
and timestamp columns are indexed since the read endpoints filter on them constantly.

## Data Quality Checks (10)

`missing_values`, `duplicate_rows`, `invalid_email`, `invalid_phone_number`,
`negative_numbers`, `outlier_iqr` (1.5×IQR), `invalid_date_future`,
`blank_strings`, `data_freshness`, `schema_mismatch`.

Each check returns a severity (`info` / `warning` / `critical`) and affected
row count. The overall **Data Quality Score** (0–100) starts at 100 and
subtracts a severity-weighted, row-proportional penalty per finding — see
`backend/validators/data_validator.py` for the exact formula.

## API Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/upload` | Upload CSV/XLSX, get row/column counts back |
| POST | `/validate?file_id=` | Preview data quality on the **raw** file (pre-ETL) |
| POST | `/etl/run` | Run full ETL pipeline (extract → transform → validate → load) |
| GET | `/etl/{run_id}/ai-summary` | Get the Gemini-generated plain-English explanation |
| GET | `/etl-history` | List past ETL runs |
| GET | `/quality-report?run_id=` | Full validation report for a completed run |
| GET | `/metrics?run_id=` | Numeric quality metrics for a run |
| GET | `/datasets` | List all uploaded files |

Interactive docs (Swagger UI) are auto-generated at `/docs` once running.

## How to Run

### 1. Install dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 2. Set up PostgreSQL
```bash
createdb dataguard
# or run backend/database/init_db.sql manually against any Postgres instance
```

### 3. Configure environment
```bash
cp .env.example .env
# edit .env: set DATABASE_URL and (optionally) GEMINI_API_KEY
```

### 4. Run the API
```bash
uvicorn backend.main:app --reload
```
Tables are created automatically on startup. Visit `http://localhost:8000/docs`.

### 5. Try it without Postgres at all
```bash
python test_pipeline.py
```
Runs extract → transform → validate directly against `datasets/sample_dataset.csv`
and prints the full report, including quality score and AI fallback summary —
no database or API server required. Useful for quickly demoing the core logic.

### 6. Connect Power BI
See `powerbi/README_powerbi.md` for connection steps, recommended pages, and DAX measures.

## Design Decisions Worth Calling Out (interview talking points)

- **AI never validates data.** The Gemini call in `ai_service.py` only receives
  already-computed findings and explains them — it cannot alter the quality
  score or invent findings. This keeps the pipeline deterministic and auditable,
  which matters a lot more for a data-quality tool than "the AI made it smarter."
- **Row-proportional, severity-weighted scoring.** A single bad row in a
  10,000-row file barely moves the score; a systemic issue does. Naive
  "count of findings" scoring would punish large clean datasets unfairly.
- **Two validation entry points.** `/validate` checks the *raw* upload (fast
  preview, nothing persisted); `run_etl_pipeline()` re-validates the *cleaned*
  data and persists it — because "quality after cleaning" is what you actually
  want to track as a trend over time, not quality before you've touched it.
- **JSONB for row storage.** Uploaded datasets have arbitrary, unpredictable
  columns. Storing cleaned rows as JSONB keeps the schema stable while still
  supporting arbitrary datasets — a deliberate trade-off against a fully
  dynamic-columns design, which would be far more complex for little practical
  gain here (the relational tables that Power BI actually reports on —
  `validation_results`, `quality_metrics` — are fully typed and indexed).
- **AI fallback.** If `GEMINI_API_KEY` is missing or the API call fails, a
  deterministic rule-based summary is returned instead — the `/etl/{run_id}/ai-summary`
  endpoint never hard-fails just because AI is unavailable.

## Future Improvements

- Referential integrity checks across multi-file uploads (currently single-file only)
- Async/background ETL execution for large files (Celery or FastAPI BackgroundTasks)
- Configurable validation rule thresholds per dataset via the API instead of `.env`
- User authentication + per-user dataset isolation
- Automated Power BI refresh via the Power BI REST API on each successful ETL run
