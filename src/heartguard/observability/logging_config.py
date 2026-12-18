"""Logging set-up for the ``heartguard`` package, with a privacy redaction filter.

Policy (docs/11 §6): log event types, counts, field *names*, model versions and
latencies; never field values or records. :class:`RedactionFilter` is a safety
net that strips record-like payloads (mappings, Pydantic models, pandas objects,
numpy arrays) accidentally passed to a logger.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Mapping
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from pydantic import BaseModel

REDACTED = "[REDACTED]"
LOGGER_NAME = "heartguard"
LOG_FILE_NAME = "heartguard.log"
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
DEFAULT_RETENTION_DAYS = 7


def _is_payload(value: object) -> bool:
    """True for objects that may carry a person's values."""
    if isinstance(value, Mapping | BaseModel):
        return True
    # Only check optional libraries that are already imported: an object cannot be
    # a pandas/numpy instance otherwise, and logging must not import them.
    pandas = sys.modules.get("pandas")
    if pandas is not None and isinstance(value, pandas.Series | pandas.DataFrame):
        return True
    numpy = sys.modules.get("numpy")
    return numpy is not None and isinstance(value, numpy.ndarray)


class RedactionFilter(logging.Filter):
    """Replace record-like payloads in a log record's message and arguments."""

    def filter(self, record: logging.LogRecord) -> bool:
        if _is_payload(record.msg):
            record.msg, record.args = REDACTED, ()
        elif isinstance(record.args, Mapping):
            # Either a single dict argument or %(name)s-style formatting: both
            # would interpolate values, so keep only the template.
            record.msg, record.args = f"{record.msg} {REDACTED}", ()
        elif record.args:
            record.args = tuple(REDACTED if _is_payload(arg) else arg for arg in record.args)
        return True


def configure_logging(
    level: str,
    log_dir: Path | None = None,
    retention_days: int = DEFAULT_RETENTION_DAYS,
) -> logging.Logger:
    """Configure the ``heartguard`` logger; safe to call more than once.

    Args:
        level: Logging level name, e.g. ``"INFO"``.
        log_dir: Directory for the rotating ``heartguard.log``; console only when omitted.
        retention_days: Daily log files kept before deletion.

    Returns:
        The configured ``heartguard`` logger.
    """
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        handlers.append(
            TimedRotatingFileHandler(
                log_dir / LOG_FILE_NAME,
                when="midnight",
                backupCount=retention_days,
                encoding="utf-8",
            )
        )
    formatter = logging.Formatter(LOG_FORMAT)
    for handler in handlers:
        # Handler-level filters also see records from child loggers
        # (heartguard.data, ...); logger-level filters would not.
        handler.addFilter(RedactionFilter())
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger
