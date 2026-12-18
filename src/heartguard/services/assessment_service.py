"""NFHS-5 model assessment and What-If (T-7.2, docs/03 §5, docs/06, docs/07).

validation -> reliability -> inference -> explanation, fail-closed: without an ACTIVE, hash-verified
model the service reports itself unavailable and no number is produced. Inputs are never logged.
"""

from __future__ import annotations

import io
import json
import logging
from typing import Any

import numpy as np

from heartguard.config.datasets import FeatureSchema, load_dataset_sources
from heartguard.config.settings import Settings
from heartguard.contracts.assessment import (
    AssessmentResponse,
    CalibrationContext,
    Contribution,
    Explanation,
    MlScenarioRequest,
    MlScenarioResponse,
)
from heartguard.errors import ArtifactError, InferenceError
from heartguard.explainability import shap_explainer
from heartguard.models import build, evaluate, registry
from heartguard.models.calibration import CalibratedModel
from heartguard.reliability import checks
from heartguard.services.risk_service import RiskRequest
from heartguard.simulation import ml_whatif

logger = logging.getLogger(__name__)

SCOPE = (
    "Learned from NFHS-5 (India, 2019-21): women aged 15-49 and men aged 15-54 who answered "
    "the survey's heart-disease question."
)
DISCLAIMERS = (
    "This shows how common reported heart disease was among survey respondents with answers like "
    "yours. It is not a diagnosis and not your future risk.",
    "A low number does not mean your heart is healthy; regular check-ups matter for everyone.",
)
SCALE_NOTES = {
    "log-odds": "Contributions are shown on the model's internal score scale, not as percentage "
    "points of probability.",
    "probability": "Contributions are on the model's uncalibrated probability scale, not the "
    "calibrated percentage shown above.",
}


class AssessmentService:
    """Loads the ACTIVE model lazily and re-loads when ACTIVE changes."""

    def __init__(self, settings: Settings, schema: FeatureSchema) -> None:
        self.settings = settings
        self.schema = schema
        self._age_by_sex: dict[str, tuple[float, float]] = {}
        self._version: str | None = None
        self._model: CalibratedModel | None = None
        self._profile: dict[str, Any] = {}
        self._explainer: Any = None
        self._bins: list[tuple[float, float, int]] = []

    def version(self) -> str | None:
        """The usable model version, or None (never raises)."""
        try:
            self._ensure_loaded()
        except ArtifactError:
            logger.warning("NFHS-5 model unavailable")
            return None
        return self._version

    def _ensure_loaded(self) -> None:
        active = registry.active_version(self.settings)
        if active is None:
            raise ArtifactError("no active model")
        if active == self._version and self._model is not None:
            return
        model, _, profile = registry.load(self.settings, active)
        if not isinstance(model, CalibratedModel):
            raise ArtifactError("active model is not a calibrated HeartGuard model")
        background = np.load(
            io.BytesIO(registry.read_artifact(self.settings, active, build.BACKGROUND_FILE)),
            allow_pickle=False,
        )
        self._age_by_sex = load_dataset_sources(self.settings).age_support_by_sex()
        self._model, self._profile, self._version = model, profile, active
        self._explainer = shap_explainer.make_explainer(model, background)
        self._bins = self._calibration_bins(active)

    def _calibration_bins(self, version: str) -> list[tuple[float, float, int]]:
        path = build.final_dir(self.settings, version) / evaluate.EVALUATION_FILE
        if not path.is_file():
            return []
        curve = json.loads(path.read_text("utf-8"))["calibration_curve"]
        return [(p[0], p[1], n) for p, n in zip(curve["points"], curve["counts"], strict=True)]

    def _context(self, p: float) -> CalibrationContext:
        if not self._bins:
            return CalibrationContext(
                evaluated=False,
                text="Calibration not yet evaluated: this number is uncalibrated / unevaluated.",
            )
        predicted, observed, rows = min(self._bins, key=lambda b: abs(b[0] - p))
        return CalibrationContext(
            evaluated=True,
            observed_rate=round(observed, 6),
            bin_rows=rows,
            text=f"In the test data, among {rows:,} respondents with similar model outputs, "
            f"{100 * observed:.1f} % reported heart disease.",
        )

    def _probability(self, request: RiskRequest) -> tuple[float | None, Any, Any]:
        if self._model is None:
            raise InferenceError("model not loaded")
        row = checks.model_row(request)
        rel = checks.reliability(request, row, self._profile, self._age_by_sex)
        if rel.support == "outside_support":
            return None, rel, row
        try:
            p = float(self._model.predict_proba(row)[0])
        except Exception as exc:  # noqa: BLE001 — fail closed without logging inputs
            raise InferenceError(f"prediction failed ({type(exc).__name__})") from None
        if not 0.0 <= p <= 1.0 or np.isnan(p):
            raise InferenceError("prediction out of range")
        return p, rel, row

    def _explain(self, row: Any) -> Explanation:
        assert self._model is not None  # noqa: S101 — set by _ensure_loaded
        try:
            local = shap_explainer.local_explanation(self._model, self.schema, self._explainer, row)
        except Exception as exc:  # noqa: BLE001 — the prediction is still shown
            logger.warning("explanation failed: %s", type(exc).__name__)
            return Explanation(
                available=False, scale_note="Explanation unavailable for this result."
            )
        contributions = tuple(
            Contribution(
                feature=c["feature"],
                label=checks.LABELS.get(c["feature"], c["feature"]),
                value=c["value"],
                direction=c["direction"],
                text=f"Compared with the average survey respondent in the reference sample, "
                f"your answer for {checks.LABELS.get(c['feature'], c['feature']).lower()} "
                f"{c['direction']} the model's score.",
            )
            for c in local["contributions"]
        )
        return Explanation(
            available=True,
            scale_note=SCALE_NOTES.get(local["scale"], ""),
            contributions=contributions,
            rest=local["rest"],
        )

    def assess(self, request: RiskRequest) -> AssessmentResponse:
        self._ensure_loaded()
        p, rel, row = self._probability(request)
        version = self._version or ""
        if p is None:
            return AssessmentResponse(
                state="withheld",
                model_version=version,
                probability=None,
                probability_pct=None,
                reliability=rel,
                calibration=CalibrationContext(evaluated=bool(self._bins), text=""),
                explanation=None,
                scope=SCOPE,
                disclaimers=DISCLAIMERS,
            )
        return AssessmentResponse(
            state="ok",
            model_version=version,
            probability=round(p, 6),
            probability_pct=round(100 * p, 1),
            reliability=rel,
            calibration=self._context(p),
            explanation=self._explain(row),
            scope=SCOPE,
            disclaimers=DISCLAIMERS,
        )

    def scenario(self, request: MlScenarioRequest) -> MlScenarioResponse:
        self._ensure_loaded()
        base_request = request.base.model_copy(deep=True)
        modified, changed = ml_whatif.apply_changes(
            base_request, request.mode, dict(request.changes)
        )
        version = self._version or ""
        base_p, base_rel, _ = self._probability(base_request)
        new_p, new_rel, _ = self._probability(modified)
        if self._version != version:
            raise InferenceError("model changed during the scenario")
        if base_p is None or new_p is None:
            return MlScenarioResponse(
                state="not_compared",
                model_version=version,
                mode=request.mode,
                label=ml_whatif.LABELS[request.mode],
                changed=changed,
                base_probability=base_p,
                modified_probability=None,
                delta_pp=None,
                relative_change=None,
                summary="Not compared: one of the two answer sets is outside the "
                "survey data the model learned from.",
                reasons=(*base_rel.reasons, *new_rel.reasons),
                disclaimers=ml_whatif.DISCLAIMERS,
            )
        delta, relative, summary = ml_whatif.summarise(base_p, new_p)
        return MlScenarioResponse(
            state="ok",
            model_version=version,
            mode=request.mode,
            label=ml_whatif.LABELS[request.mode],
            changed=changed,
            base_probability=round(base_p, 6),
            modified_probability=round(new_p, 6),
            delta_pp=delta,
            relative_change=relative,
            summary=summary,
            disclaimers=ml_whatif.DISCLAIMERS,
        )
