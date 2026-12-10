"""Privacy tests: values must never reach log output (docs/11 §6)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pydantic import BaseModel

from heartguard.observability import REDACTED, configure_logging
from heartguard.observability.logging_config import LOG_FILE_NAME

pytestmark = pytest.mark.unit

SECRET_VALUES = ("47123", "18877", "synthetic-sex-value")


class _SyntheticInput(BaseModel):
    age_years: int
    systolic_bp_mmhg: int
    sex: str


@pytest.fixture
def log_file(tmp_path: Path) -> Iterator[Path]:
    logger = configure_logging("DEBUG", log_dir=tmp_path)
    yield tmp_path / LOG_FILE_NAME
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def _read(path: Path) -> str:
    for handler in logging.getLogger("heartguard").handlers:
        handler.flush()
    return path.read_text(encoding="utf-8")


def _assert_no_values(text: str) -> None:
    for value in SECRET_VALUES:
        assert value not in text


def test_dict_argument_is_redacted(
    log_file: Path, synthetic_assessment_payload: dict[str, object]
) -> None:
    logging.getLogger("heartguard.services").info("received %s", synthetic_assessment_payload)
    text = _read(log_file)
    _assert_no_values(text)
    assert "received %s " + REDACTED in text


def test_mapping_style_format_is_redacted(
    log_file: Path, synthetic_assessment_payload: dict[str, object]
) -> None:
    logging.getLogger("heartguard").info("age=%(age_years)s", synthetic_assessment_payload)
    _assert_no_values(_read(log_file))


def test_dict_as_message_is_redacted(
    log_file: Path, synthetic_assessment_payload: dict[str, object]
) -> None:
    logging.getLogger("heartguard").warning(synthetic_assessment_payload)
    text = _read(log_file)
    _assert_no_values(text)
    assert REDACTED in text


@pytest.mark.parametrize(
    "make_payload",
    [
        pytest.param(lambda p: _SyntheticInput.model_validate(p), id="pydantic"),
        pytest.param(lambda p: pd.Series(p), id="series"),
        pytest.param(lambda p: pd.DataFrame([p]), id="dataframe"),
        pytest.param(lambda p: np.array([47123, 18877]), id="ndarray"),
    ],
)
def test_record_like_argument_is_redacted(
    log_file: Path,
    synthetic_assessment_payload: dict[str, object],
    make_payload: Callable[[dict[str, object]], object],
) -> None:
    payload = make_payload(synthetic_assessment_payload)
    logging.getLogger("heartguard.data").error("step failed for %s after %d rows", payload, 3)
    text = _read(log_file)
    _assert_no_values(text)
    assert f"step failed for {REDACTED} after 3 rows" in text


def test_counts_and_field_names_are_kept(log_file: Path) -> None:
    logging.getLogger("heartguard").info("validation failed: %d errors in %s", 2, "age_years")
    assert "validation failed: 2 errors in age_years" in _read(log_file)


def test_reconfiguring_does_not_duplicate_handlers(tmp_path: Path) -> None:
    configure_logging("INFO", log_dir=tmp_path)
    logger = configure_logging("WARNING", log_dir=tmp_path)
    try:
        assert len(logger.handlers) == 2
        assert logger.level == logging.WARNING
    finally:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()


def test_console_only_without_log_dir() -> None:
    logger = configure_logging("INFO")
    try:
        assert [type(h) for h in logger.handlers] == [logging.StreamHandler]
    finally:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()
