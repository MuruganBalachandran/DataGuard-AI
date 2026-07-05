"""
Quick standalone smoke test for the extract -> transform -> validate pipeline,
using the sample dataset. Doesn't touch the database or FastAPI — just proves
the core ETL/validation logic works end to end.

Run: python test_pipeline.py
"""

import sys

sys.path.insert(0, ".")

from backend.etl.extract import extract_dataframe
from backend.etl.transform import run_transform_pipeline
from backend.validators.data_validator import build_validation_report

FILE_PATH = "datasets/sample_dataset.csv"

print("=" * 60)
print("1) EXTRACT")
print("=" * 60)
df = extract_dataframe(FILE_PATH)
print(df)
print(f"\nShape: {df.shape}")

print("\n" + "=" * 60)
print("2) TRANSFORM")
print("=" * 60)
clean_df, log = run_transform_pipeline(df)
for line in log:
    print(f" - {line}")
print(f"\nCleaned shape: {clean_df.shape}")
print(clean_df)

print("\n" + "=" * 60)
print("3) VALIDATE")
print("=" * 60)
report = build_validation_report(clean_df)
print(f"Quality Score: {report['quality_score']}/100")
print(f"Total Rows: {report['total_rows']}, Total Columns: {report['total_columns']}")
print(f"Findings: {len(report['findings'])}")
for f in report["findings"]:
    print(f" - [{f['severity'].upper()}] {f['check_name']} (col={f['column_name']}): {f['details']}")

print("\n" + "=" * 60)
print("4) AI SUMMARY (fallback, no API key needed)")
print("=" * 60)
from backend.services.ai_service import _fallback_summary

summary = _fallback_summary(report["total_rows"], report["total_columns"], report["quality_score"], report["findings"])
print(summary)
