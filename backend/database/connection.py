"""
Database engine/session setup.

Uses SQLAlchemy's engine + sessionmaker pattern with a FastAPI dependency
(get_db) so every request gets its own session and connections are always
closed, even if the request raises an exception.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.config.settings import settings

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, future=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

Base = declarative_base()


def get_db():
    """FastAPI dependency: yields a DB session and guarantees it is closed after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables. Called on startup — safe to run repeatedly (no-op if tables already exist)."""
    from backend.models import models  # noqa: F401  (ensures models are registered on Base)

    Base.metadata.create_all(bind=engine)
