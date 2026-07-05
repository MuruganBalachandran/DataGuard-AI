"""
DataGuard AI — FastAPI application entrypoint.

Run with:
    uvicorn backend.main:app --reload

Interactive API docs available at /docs once running.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import routes_etl, routes_reports, routes_upload, routes_validate
from backend.config.settings import settings
from backend.database.connection import init_db
from backend.utils.logger import get_logger

logger = get_logger(__name__)

app = FastAPI(
    title=settings.APP_NAME,
    description="Intelligent Data Quality & ETL Pipeline with AI-generated data quality explanations.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_upload.router)
app.include_router(routes_validate.router)
app.include_router(routes_etl.router)
app.include_router(routes_reports.router)


@app.on_event("startup")
def on_startup():
    logger.info(f"Starting {settings.APP_NAME} (env={settings.ENV})")
    init_db()
    logger.info("Database tables verified/created.")


@app.get("/", tags=["Health"])
def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.ENV}
