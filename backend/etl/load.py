"""
Load stage of the ETL pipeline.
Writes the cleaned DataFrame into the dataset_records table as JSON rows,
scoped to a specific etl_run so history/versioning across runs is preserved.
"""

import json

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.models.models import DatasetRecord
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def _json_safe(value):
    """Converts pandas/numpy types (Timestamp, NaN, int64, etc.) into JSON-serializable Python types."""
    if pd.isna(value):
        return None
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def load_dataframe(db: Session, etl_run_id: int, df: pd.DataFrame, batch_size: int = 500) -> int:
    """Bulk-inserts cleaned rows as JSON. Returns the number of rows loaded."""
    records = []
    for idx, row in df.iterrows():
        row_dict = {col: _json_safe(val) for col, val in row.items()}
        records.append(DatasetRecord(etl_run_id=etl_run_id, row_index=int(idx), data=row_dict))

    total = 0
    for i in range(0, len(records), batch_size):
        batch = records[i : i + batch_size]
        db.bulk_save_objects(batch)
        db.commit()
        total += len(batch)

    logger.info(f"Loaded {total} rows into dataset_records for etl_run_id={etl_run_id}")
    return total
