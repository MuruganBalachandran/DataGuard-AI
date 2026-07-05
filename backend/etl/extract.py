"""
Extract stage of the ETL pipeline.
Responsible only for reading raw files into a pandas DataFrame — no cleaning here,
so that "what changed during transform" stays auditable and testable in isolation.
"""

import os

import pandas as pd

from backend.utils.logger import get_logger

logger = get_logger(__name__)


class ExtractError(Exception):
    pass


def extract_dataframe(file_path: str) -> pd.DataFrame:
    """Read a CSV or Excel file into a DataFrame. Raises ExtractError on unsupported/corrupt files."""
    if not os.path.exists(file_path):
        raise ExtractError(f"File not found: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()
    logger.info(f"Extracting data from {file_path} (type={ext})")

    try:
        if ext == ".csv":
            df = pd.read_csv(file_path)
        elif ext in (".xlsx", ".xls"):
            df = pd.read_excel(file_path)
        else:
            raise ExtractError(f"Unsupported file extension: {ext}")
    except Exception as exc:
        logger.error(f"Failed to extract {file_path}: {exc}")
        raise ExtractError(f"Could not parse file: {exc}") from exc

    if df.empty:
        logger.warning(f"Extracted dataframe from {file_path} is empty")

    logger.info(f"Extracted {len(df)} rows, {len(df.columns)} columns")
    return df
