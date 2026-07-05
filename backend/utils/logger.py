"""
Centralized logging setup.
Writes to both console and a rotating file so ETL/validation/API activity
is auditable — important for a data quality tool where "why did this row fail"
needs to be traceable after the fact.
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from backend.config.settings import settings


def get_logger(name: str) -> logging.Logger:
    os.makedirs(settings.LOG_DIR, exist_ok=True)

    logger = logging.getLogger(name)
    if logger.handlers:
        # Avoid duplicate handlers if get_logger() is called multiple times
        return logger

    logger.setLevel(settings.LOG_LEVEL)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        os.path.join(settings.LOG_DIR, "dataguard.log"),
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
    )
    file_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger
