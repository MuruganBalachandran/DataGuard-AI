"""
Transform stage of the ETL pipeline.

Each cleaning step is a small, independent function that takes and returns a
DataFrame, plus appends a human-readable line to a shared `log` list. This
keeps the pipeline composable (easy to reorder/disable steps) and gives the
AI explanation feature something concrete to summarize later.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from backend.utils.helpers import is_valid_email, is_valid_phone, standardize_column_name
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def standardize_columns(df: pd.DataFrame, log: list[str]) -> pd.DataFrame:
    original = list(df.columns)
    df.columns = [standardize_column_name(c) for c in df.columns]
    log.append(f"Standardized {len(original)} column names to snake_case.")
    return df


def trim_whitespace(df: pd.DataFrame, log: list[str]) -> pd.DataFrame:
    obj_cols = df.select_dtypes(include=["object"]).columns
    for col in obj_cols:
        df[col] = df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)
    log.append(f"Trimmed whitespace on {len(obj_cols)} text column(s).")
    return df


def remove_duplicate_rows(df: pd.DataFrame, log: list[str]) -> pd.DataFrame:
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    removed = before - len(df)
    log.append(f"Removed {removed} exact duplicate row(s).")
    return df


def convert_dates(df: pd.DataFrame, log: list[str], date_like_hint: str = "date") -> pd.DataFrame:
    """Attempts to parse columns whose name suggests a date, or whose values largely parse as dates."""
    converted = []
    for col in df.columns:
        should_try = date_like_hint in col.lower()
        if not should_try and df[col].dtype == object:
            sample = df[col].dropna().astype(str).head(20)
            if len(sample) > 0:
                parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
                should_try = parsed.notna().mean() > 0.7

        if should_try:
            df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")
            converted.append(col)

    if converted:
        log.append(f"Converted {len(converted)} column(s) to datetime: {', '.join(converted)}.")
    return df


def handle_null_values(df: pd.DataFrame, log: list[str]) -> pd.DataFrame:
    """
    Numeric NULLs -> filled with column median (documented, defensible default).
    Text NULLs -> left as NaN but flagged in validation, since silently guessing
    text values (e.g. names) can introduce incorrect data.
    """
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    filled_cols = []
    for col in numeric_cols:
        if df[col].isna().any():
            median_val = df[col].median()
            df[col] = df[col].fillna(median_val)
            filled_cols.append(col)

    if filled_cols:
        log.append(f"Filled missing numeric values in {len(filled_cols)} column(s) using median imputation.")
    return df


def standardize_categorical_values(df: pd.DataFrame, log: list[str]) -> pd.DataFrame:
    """Normalizes casing/whitespace in low-cardinality text columns (e.g. 'Male'/'male '/'MALE' -> 'male')."""
    obj_cols = df.select_dtypes(include=["object"]).columns
    normalized = []
    for col in obj_cols:
        nunique = df[col].nunique(dropna=True)
        if 0 < nunique <= 20:  # heuristic: likely categorical, not free text
            df[col] = df[col].apply(lambda x: x.strip().lower() if isinstance(x, str) else x)
            normalized.append(col)

    if normalized:
        log.append(f"Standardized categorical casing in {len(normalized)} column(s): {', '.join(normalized)}.")
    return df


def remove_impossible_values(df: pd.DataFrame, log: list[str]) -> pd.DataFrame:
    """
    Removes structurally impossible values, e.g. negative counts/ages in columns
    whose name implies a non-negative quantity. Conservative by design — only
    acts on strong name-based signals to avoid destroying legitimate negative
    values (like a 'balance' or 'profit_loss' column).
    """
    nonneg_hints = ("age", "count", "quantity", "qty", "years", "score")
    fixed_cols = []
    for col in df.columns:
        if any(h in col.lower() for h in nonneg_hints) and pd.api.types.is_numeric_dtype(df[col]):
            mask = df[col] < 0
            if mask.any():
                df.loc[mask, col] = np.nan
                fixed_cols.append(col)

    if fixed_cols:
        log.append(f"Nulled out impossible negative values in {len(fixed_cols)} column(s): {', '.join(fixed_cols)}.")
    return df


def run_transform_pipeline(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Runs the full transform pipeline in order and returns the cleaned DataFrame plus a step-by-step log."""
    log: list[str] = []
    df = standardize_columns(df, log)
    df = trim_whitespace(df, log)
    df = remove_duplicate_rows(df, log)
    df = convert_dates(df, log)
    df = standardize_categorical_values(df, log)
    df = remove_impossible_values(df, log)
    df = handle_null_values(df, log)

    logger.info(f"Transform pipeline complete: {len(log)} steps applied")
    for line in log:
        logger.info(f"  - {line}")

    return df, log


def detect_email_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if "email" in c.lower()]


def detect_phone_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if re.search(r"phone|mobile|contact_no", c.lower())]
