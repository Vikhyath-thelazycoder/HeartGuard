from __future__ import annotations

import pytest

from heartguard import errors

pytestmark = pytest.mark.unit

DOCUMENTED_ERRORS = [
    "ConfigError",
    "ProvenanceError",
    "IngestionError",
    "DataValidationError",
    "ExcessiveExclusionError",
    "LeakageError",
    "SplitError",
    "TrainingError",
    "CalibrationError",
    "ArtifactError",
    "SchemaMismatchError",
    "InferenceError",
    "ExplanationError",
    "ScenarioValidationError",
    "ReevaluationRefused",
]


@pytest.mark.parametrize("name", DOCUMENTED_ERRORS)
def test_documented_error_derives_from_heartguard_error(name: str) -> None:
    assert issubclass(getattr(errors, name), errors.HeartGuardError)


def test_excessive_exclusion_is_a_data_validation_error() -> None:
    assert issubclass(errors.ExcessiveExclusionError, errors.DataValidationError)
