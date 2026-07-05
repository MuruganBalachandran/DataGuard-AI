"""
Small, reusable helper functions used across ETL and validation modules.
"""

import re
import time
import uuid
from contextlib import contextmanager
from datetime import datetime

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
PHONE_REGEX = re.compile(r"^\+?\d{1,3}?[\s-]?\(?\d{2,4}\)?[\s-]?\d{3,4}[\s-]?\d{3,4}$")


def generate_run_id() -> str:
    """Unique identifier for a single ETL/validation run — used to correlate logs, metrics, and DB rows."""
    return f"run_{uuid.uuid4().hex[:12]}"


def is_valid_email(value: str) -> bool:
    if value is None or str(value).strip() == "":
        return False
    return bool(EMAIL_REGEX.match(str(value).strip()))


def is_valid_phone(value: str) -> bool:
    if value is None or str(value).strip() == "":
        return False
    digits_only = re.sub(r"\D", "", str(value))
    return 7 <= len(digits_only) <= 15 and bool(PHONE_REGEX.match(str(value).strip()))


def standardize_column_name(name: str) -> str:
    """snake_case, trimmed, no special characters — keeps DB schema consistent regardless of source formatting."""
    name = str(name).strip().lower()
    name = re.sub(r"[^\w]+", "_", name)
    name = re.sub(r"_+", "_", name).strip("_")
    return name or "unnamed_column"


@contextmanager
def timed_operation():
    """Context manager returning elapsed time in seconds; used to log ETL/validation processing time."""
    start = time.perf_counter()
    result = {"elapsed_seconds": 0.0}
    try:
        yield result
    finally:
        result["elapsed_seconds"] = round(time.perf_counter() - start, 4)


def utcnow() -> datetime:
    return datetime.utcnow()
