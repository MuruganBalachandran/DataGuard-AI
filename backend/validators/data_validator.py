"""
Validation engine: runs all rule checks against a DataFrame, computes an
overall Data Quality Score, and returns a structured report.

Score formula (0-100):
    Start at 100. Subtract weighted penalties per finding, scaled by the
    proportion of rows affected, so a single bad row in a 10,000-row dataset
    barely moves the score while a systemic issue does. Severity determines
    the penalty weight. Score is floored at 0.
"""

from __future__ import annotations

import pandas as pd

from backend.utils.logger import get_logger
from backend.validators.rules import ALL_CHECKS

logger = get_logger(__name__)

SEVERITY_WEIGHTS = {"info": 1.0, "warning": 3.0, "critical": 6.0}
MAX_SCORE = 100.0


def run_all_validations(df: pd.DataFrame) -> list[dict]:
    findings: list[dict] = []
    for check_fn in ALL_CHECKS:
        try:
            findings.extend(check_fn(df))
        except Exception as exc:
            logger.error(f"Validation check '{check_fn.__name__}' failed: {exc}")
    return findings


def compute_quality_score(findings: list[dict], total_rows: int) -> float:
    if total_rows == 0:
        return 0.0

    score = MAX_SCORE
    for f in findings:
        weight = SEVERITY_WEIGHTS.get(f["severity"], 1.0)
        affected_ratio = min(f["affected_rows"] / total_rows, 1.0) if f["affected_rows"] else 0.02
        penalty = weight * affected_ratio * 20  # scaling factor tuned so a handful of small issues -> minor deduction
        score -= penalty

    return round(max(score, 0.0), 2)


def build_validation_report(df: pd.DataFrame) -> dict:
    """Returns {findings: [...], quality_score: float, total_rows, total_columns}."""
    findings = run_all_validations(df)
    total_rows = len(df)
    total_columns = len(df.columns)
    score = compute_quality_score(findings, total_rows)

    logger.info(
        f"Validation complete: {len(findings)} finding(s), quality_score={score}, "
        f"rows={total_rows}, columns={total_columns}"
    )

    return {
        "findings": findings,
        "quality_score": score,
        "total_rows": total_rows,
        "total_columns": total_columns,
    }
