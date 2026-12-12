"""
Simple, development-friendly logging configuration for MeetBuddy.

Why this file exists:
- Using Python's built-in `logging` module is much cleaner than `print()` statements
  because every log line automatically includes a timestamp, severity level
  (INFO, WARNING, ERROR), and module name.
- Keeps logging lightweight without introducing heavy external monitoring tools.
"""

import logging
import sys

from app.core.config import settings


def configure_logging() -> None:
    """Configure readable console logging for the FastAPI application."""
    log_level_name = settings.LOG_LEVEL.upper()
    log_level = getattr(logging, log_level_name, logging.INFO)

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
        force=True,
    )


def get_logger(name: str) -> logging.Logger:
    """Return a named logger for any backend module (e.g. `get_logger(__name__)`)."""
    return logging.getLogger(name)
