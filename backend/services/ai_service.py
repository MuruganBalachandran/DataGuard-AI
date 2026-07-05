"""
AI explanation service.

Purpose: turn a structured validation report into a plain-English summary,
cleaning suggestions, and business-impact notes. The AI NEVER performs or
overrides validation logic — it only receives already-computed findings and
summarizes them. This separation matters: validation results must stay
deterministic and auditable, while the AI layer is purely explanatory and
can be swapped/disabled without affecting data quality scoring.
"""

from __future__ import annotations

from backend.config.settings import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

PROMPT_TEMPLATE = """You are a senior data quality analyst. Analyze the following data quality report.

Dataset summary:
- Total rows: {total_rows}
- Total columns: {total_columns}
- Data Quality Score: {quality_score}/100

Validation findings:
{findings_text}

Please:
1. Explain the key issues in simple, non-technical English.
2. Suggest concrete steps to clean or fix the data.
3. Mention the possible business impact if these issues are not addressed.

Keep the response concise (under 250 words), structured with short headers."""


def _format_findings(findings: list[dict]) -> str:
    if not findings:
        return "No issues were found. The dataset passed all validation checks."
    lines = []
    for f in findings[:25]:  # cap to keep prompt size sane on very messy datasets
        col = f.get("column_name") or "N/A"
        lines.append(
            f"- [{f['severity'].upper()}] {f['check_name']} (column: {col}, "
            f"affected rows: {f['affected_rows']}): {f['details']}"
        )
    if len(findings) > 25:
        lines.append(f"...and {len(findings) - 25} more finding(s).")
    return "\n".join(lines)


def generate_ai_explanation(total_rows: int, total_columns: int, quality_score: float, findings: list[dict]) -> str:
    """Calls Gemini to produce a plain-English explanation. Falls back to a rule-based summary if AI is disabled/unavailable."""
    if not settings.AI_ENABLED or not settings.GEMINI_API_KEY:
        logger.warning("AI explanation requested but AI_ENABLED is False or no API key set — using fallback summary.")
        return _fallback_summary(total_rows, total_columns, quality_score, findings)

    prompt = PROMPT_TEMPLATE.format(
        total_rows=total_rows,
        total_columns=total_columns,
        quality_score=quality_score,
        findings_text=_format_findings(findings),
    )

    try:
        import google.generativeai as genai  # imported lazily: optional dependency, only needed when AI is enabled

        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel(settings.GEMINI_MODEL)
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as exc:
        logger.error(f"Gemini API call failed: {exc}")
        return _fallback_summary(total_rows, total_columns, quality_score, findings)


def _fallback_summary(total_rows: int, total_columns: int, quality_score: float, findings: list[dict]) -> str:
    """Deterministic, no-AI summary — used if the API key is missing or the call fails, so the endpoint never breaks."""
    if not findings:
        return (
            f"This dataset ({total_rows} rows, {total_columns} columns) scored {quality_score}/100 "
            f"and passed all validation checks. No cleaning action is required."
        )

    critical = [f for f in findings if f["severity"] == "critical"]
    warning = [f for f in findings if f["severity"] == "warning"]

    summary = (
        f"This dataset ({total_rows} rows, {total_columns} columns) scored {quality_score}/100. "
        f"{len(critical)} critical and {len(warning)} warning-level issue(s) were found. "
    )
    if critical:
        summary += (
            f"Critical issues (e.g. {critical[0]['check_name']} in '{critical[0]['column_name']}') "
            "should be fixed before this data is used for reporting or downstream models. "
        )
    summary += (
        "Recommended next steps: review flagged columns, correct or remove invalid entries, "
        "and re-run validation. Left unaddressed, these issues can lead to inaccurate analytics, "
        "broken downstream integrations, or incorrect business decisions."
    )
    return summary
