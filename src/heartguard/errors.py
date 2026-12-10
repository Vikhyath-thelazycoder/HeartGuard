"""Exception hierarchy for HeartGuard.

Messages must help the developer and must never contain health values
(see docs/12 §5 and docs/11 §6).
"""

from __future__ import annotations


class HeartGuardError(Exception):
    """Base class for every error raised by HeartGuard."""


class ConfigError(HeartGuardError):
    """Configuration file or environment variable is missing or invalid."""


class ProvenanceError(HeartGuardError):
    """Dataset file does not match its registered source or checksum."""


class IngestionError(HeartGuardError):
    """A raw archive could not be unpacked or read within the configured limits."""


class DataValidationError(HeartGuardError):
    """A data frame failed its schema or domain checks."""


class ExcessiveExclusionError(DataValidationError):
    """Cleaning excluded more rows than the configured limit allows."""


class LeakageError(HeartGuardError):
    """A leakage audit check failed."""


class SplitError(HeartGuardError):
    """Split assignment is invalid or was used incorrectly."""


class TrainingError(HeartGuardError):
    """Model training failed."""


class CalibrationError(HeartGuardError):
    """Probability calibration failed."""


class ArtifactError(HeartGuardError):
    """A model artifact is missing, unreadable or fails its hash check."""


class SchemaMismatchError(HeartGuardError):
    """Input columns do not match the schema a model was trained on."""


class InferenceError(HeartGuardError):
    """A prediction could not be produced; the result stays failed."""


class ExplanationError(HeartGuardError):
    """An explanation could not be produced."""


class ScenarioValidationError(HeartGuardError):
    """A What-If scenario requests a change that is not allowed."""


class ReevaluationRefused(HeartGuardError):  # noqa: N818 - name fixed by docs/12 §5
    """Re-running the final test-set evaluation was refused."""


class ContractError(HeartGuardError):
    """A device frame does not match the Bluetooth data contract (docs/28 §4)."""
