"""
Individual data-quality check functions.

Each function inspects a DataFrame and returns a list of finding dicts:
    {
        "check_name": str,
        "column_name": str | None,
        "severity": "info" | "warning" | "critical",
        "affected_rows": int,
        "details": str,
    }

Keeping each check as a pure function (df -> findings) makes them independently
unit-testable and lets the validation engine simply run all of them and merge results.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from backend.config.settings import settings
from backend.etl.transform import detect_email_columns, detect_phone_columns
from backend.utils.helpers import is_valid_email, is_valid_phone

Finding = dict


def check_missing_values(df: pd.DataFrame) -> list[Finding]:
    findings = []
    for col in df.columns:
        missing = int(df[col].isna().sum())
        if missing > 0:
            findings.append(
                {
                    "check_name": "missing_values",
                    "column_name": col,
                    "severity": "warning" if missing / len(df) < 0.3 else "critical",
                    "affected_rows": missing,
                    "details": f"{missing} missing value(s) ({missing / len(df):.1%}) in '{col}'.",
                }
            )
    return findings


def check_duplicate_rows(df: pd.DataFrame) -> list[Finding]:
    dup_count = int(df.duplicated().sum())
    if dup_count == 0:
        return []
    return [
        {
            "check_name": "duplicate_rows",
            "column_name": None,
            "severity": "warning",
            "affected_rows": dup_count,
            "details": f"{dup_count} duplicate row(s) detected (post-cleaning; should normally be 0).",
        }
    ]


def check_invalid_emails(df: pd.DataFrame) -> list[Finding]:
    findings = []
    for col in detect_email_columns(df):
        invalid_mask = ~df[col].apply(is_valid_email)
        invalid_mask &= df[col].notna()
        invalid_count = int(invalid_mask.sum())
        if invalid_count > 0:
            findings.append(
                {
                    "check_name": "invalid_email",
                    "column_name": col,
                    "severity": "critical",
                    "affected_rows": invalid_count,
                    "details": f"{invalid_count} malformed email address(es) in '{col}'.",
                }
            )
    return findings


def check_invalid_phone_numbers(df: pd.DataFrame) -> list[Finding]:
    findings = []
    for col in detect_phone_columns(df):
        invalid_mask = ~df[col].apply(is_valid_phone)
        invalid_mask &= df[col].notna()
        invalid_count = int(invalid_mask.sum())
        if invalid_count > 0:
            findings.append(
                {
                    "check_name": "invalid_phone_number",
                    "column_name": col,
                    "severity": "warning",
                    "affected_rows": invalid_count,
                    "details": f"{invalid_count} malformed phone number(s) in '{col}'.",
                }
            )
    return findings


def check_negative_numbers(df: pd.DataFrame) -> list[Finding]:
    findings = []
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    for col in numeric_cols:
        negative_count = int((df[col] < 0).sum())
        if negative_count > 0:
            findings.append(
                {
                    "check_name": "negative_numbers",
                    "column_name": col,
                    "severity": "info",
                    "affected_rows": negative_count,
                    "details": f"{negative_count} negative value(s) in numeric column '{col}'.",
                }
            )
    return findings


def check_outliers_iqr(df: pd.DataFrame) -> list[Finding]:
    findings = []
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    multiplier = settings.OUTLIER_IQR_MULTIPLIER
    for col in numeric_cols:
        series = df[col].dropna()
        if len(series) < 4:
            continue
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        lower, upper = q1 - multiplier * iqr, q3 + multiplier * iqr
        outlier_count = int(((series < lower) | (series > upper)).sum())
        if outlier_count > 0:
            findings.append(
                {
                    "check_name": "outlier_iqr",
                    "column_name": col,
                    "severity": "info",
                    "affected_rows": outlier_count,
                    "details": f"{outlier_count} statistical outlier(s) in '{col}' (outside [{lower:.2f}, {upper:.2f}]).",
                }
            )
    return findings


def check_invalid_dates(df: pd.DataFrame) -> list[Finding]:
    findings = []
    date_cols = df.select_dtypes(include=["datetime64[ns]"]).columns
    now = pd.Timestamp.now()
    for col in date_cols:
        future_mask = df[col] > now
        future_count = int(future_mask.sum())
        if future_count > 0:
            findings.append(
                {
                    "check_name": "invalid_date_future",
                    "column_name": col,
                    "severity": "warning",
                    "affected_rows": future_count,
                    "details": f"{future_count} date(s) in '{col}' are in the future.",
                }
            )
    return findings


def check_blank_strings(df: pd.DataFrame) -> list[Finding]:
    findings = []
    obj_cols = df.select_dtypes(include=["object"]).columns
    for col in obj_cols:
        blank_mask = df[col].apply(lambda x: isinstance(x, str) and x.strip() == "")
        blank_count = int(blank_mask.sum())
        if blank_count > 0:
            findings.append(
                {
                    "check_name": "blank_strings",
                    "column_name": col,
                    "severity": "info",
                    "affected_rows": blank_count,
                    "details": f"{blank_count} blank/empty string value(s) in '{col}'.",
                }
            )
    return findings


def check_data_freshness(df: pd.DataFrame) -> list[Finding]:
    """Flags datasets whose most recent date-typed value is older than the configured freshness threshold."""
    findings = []
    date_cols = df.select_dtypes(include=["datetime64[ns]"]).columns
    threshold = timedelta(days=settings.DATA_FRESHNESS_DAYS)
    now = pd.Timestamp.now()

    for col in date_cols:
        max_date = df[col].max()
        if pd.isna(max_date):
            continue
        age = now - max_date
        if age > threshold:
            findings.append(
                {
                    "check_name": "data_freshness",
                    "column_name": col,
                    "severity": "info",
                    "affected_rows": 0,
                    "details": f"Most recent date in '{col}' is {age.days} days old (threshold: {settings.DATA_FRESHNESS_DAYS}).",
                }
            )
    return findings


def check_schema_consistency(df: pd.DataFrame) -> list[Finding]:
    """Flags columns with mixed types within a single object column — a common sign of dirty source data."""
    findings = []
    obj_cols = df.select_dtypes(include=["object"]).columns
    for col in obj_cols:
        non_null = df[col].dropna()
        if non_null.empty:
            continue
        type_set = set(type(v).__name__ for v in non_null)
        if len(type_set) > 1:
            findings.append(
                {
                    "check_name": "schema_mismatch",
                    "column_name": col,
                    "severity": "warning",
                    "affected_rows": len(non_null),
                    "details": f"Column '{col}' contains mixed types: {', '.join(sorted(type_set))}.",
                }
            )
    return findings


ALL_CHECKS = [
    check_missing_values,
    check_duplicate_rows,
    check_invalid_emails,
    check_invalid_phone_numbers,
    check_negative_numbers,
    check_outliers_iqr,
    check_invalid_dates,
    check_blank_strings,
    check_data_freshness,
    check_schema_consistency,
]
