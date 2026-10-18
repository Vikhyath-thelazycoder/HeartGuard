"""Exception hierarchy for HEARTWISE.

Messages must help the developer and must never contain health values
(see docs/12 §5 and docs/11 §6).
"""

from __future__ import annotations


class HeartwiseError(Exception):
    """Base class for every error raised by HEARTWISE."""


class ConfigError(HeartwiseError):
    """Configuration file or environment variable is missing or invalid."""


class ProvenanceError(HeartwiseError):
    """Dataset file does not match its registered source or checksum."""


class IngestionError(HeartwiseError):
    """A raw archive could not be unpacked or read within the configured limits."""


class DataValidationError(HeartwiseError):
    """A data frame failed its schema or domain checks."""


class ExcessiveExclusionError(DataValidationError):
    """Cleaning excluded more rows than the configured limit allows."""


class LeakageError(HeartwiseError):
    """A leakage audit check failed."""


class SplitError(HeartwiseError):
    """Split assignment is invalid or was used incorrectly."""


class TrainingError(HeartwiseError):
    """Model training failed."""


class CalibrationError(HeartwiseError):
    """Probability calibration failed."""


class ArtifactError(HeartwiseError):
    """A model artifact is missing, unreadable or fails its hash check."""


class SchemaMismatchError(HeartwiseError):
    """Input columns do not match the schema a model was trained on."""


class InferenceError(HeartwiseError):
    """A prediction could not be produced; the result stays failed."""


class ExplanationError(HeartwiseError):
    """An explanation could not be produced."""


class ScenarioValidationError(HeartwiseError):
    """A What-If scenario requests a change that is not allowed."""


class ReevaluationRefused(HeartwiseError):  # noqa: N818 - name fixed by docs/12 §5
    """Re-running the final test-set evaluation was refused."""
