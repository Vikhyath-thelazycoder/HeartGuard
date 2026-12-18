"""Report payloads for the Model & Data page (docs/09 §3).

Only an allow-list of report names is served (no user-controlled paths). ML reports are
read from ``reports/`` once the pipeline has produced them; until then they are absent
and the page shows "Not yet available". The risk-engine check is computed live.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from heartguard.config import Settings
from heartguard.risk.who_cvd import RiskInput, WhoCvdEngine

CHARTS_FILE = Path("configs") / "who_cvd_south_asia_charts.json"
# Report name -> JSON file under reports/ written by the pipeline (P3-P6).
FILE_REPORTS: dict[str, Path] = {
    "data-quality": Path("data_quality") / "data_quality.json",
    "model-comparison": Path("experiments") / "model_comparison.json",
    "calibration": Path("final_evaluation") / "calibration.json",
    "final-evaluation": Path("final_evaluation") / "evaluation.json",
    "explanations": Path("final_evaluation") / "shap_global.json",
    "versions": Path("final_evaluation") / "versions.json",
    # Simulated 10-year cohort (P14-P15, D-048); labelled as simulated wherever shown (OQ-15).
    "cohort-validation": Path("cohort") / "validation.json",
    "cohort-model-comparison": Path("cohort") / "model_comparison.json",
    "cohort-evaluation": Path("cohort") / "evaluation.json",
}
# P19 real multi-year risk (NHANES + linked mortality, T-19.5); primary outcome, both feature sets.
for _fs in ("laboratory", "office"):
    FILE_REPORTS[f"survival-models-{_fs}"] = Path("survival") / f"model_comparison_heart_{_fs}.json"
    FILE_REPORTS[f"survival-evaluation-{_fs}"] = Path("survival") / f"evaluation_heart_{_fs}.json"
    FILE_REPORTS[f"survival-external-{_fs}"] = Path("survival") / f"external_heart_{_fs}.json"
FILE_REPORTS["survival-counts"] = Path("survival") / "counts.json"
FILE_REPORTS["survival-india"] = Path("survival") / "india_heart_office.json"
COHORT_LANDMARKS = Path("cohort")  # evaluation_L<n>.json, one per evaluated landmark (T-15.7)


class ReportService:
    """Serves report JSON by name."""

    def __init__(self, settings: Settings, engine: WhoCvdEngine) -> None:
        self.settings = settings
        self.engine = engine
        self._risk_check: dict[str, Any] | None = None

    def get(self, name: str) -> dict[str, Any] | None:
        if name == "risk-engine":
            return self.risk_engine_check()
        if name == "data-sources":
            return self.data_sources()
        if name == "cohort-landmarks":
            return self.cohort_landmarks()
        relative = FILE_REPORTS.get(name)
        if relative is None:
            return None
        path = self.settings.reports_dir / relative
        if not path.is_file():
            return None
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data

    def cohort_landmarks(self) -> dict[str, Any] | None:
        """Every evaluated landmark model, in landmark order (none yet -> not available)."""
        folder = self.settings.reports_dir / COHORT_LANDMARKS
        files = sorted(folder.glob("evaluation_L*.json")) if folder.is_dir() else []
        if not files:
            return None
        reports = [json.loads(p.read_text(encoding="utf-8")) for p in files]
        return {"landmarks": sorted(reports, key=lambda r: r["landmark"])}

    def data_sources(self) -> dict[str, Any]:
        """Configured survey files with published counts and, once extracted, measured counts."""
        from heartguard.config.datasets import load_dataset_sources
        from heartguard.contracts.manifests import ExtractManifest
        from heartguard.data.ingestion import interim_dir

        sources = []
        for source in load_dataset_sources(self.settings).sources:
            manifest_path = interim_dir(self.settings) / f"{source.extract_stem}.json"
            measured = None
            if manifest_path.is_file():
                manifest = ExtractManifest.model_validate_json(manifest_path.read_text("utf-8"))
                measured = {
                    "rows": manifest.row_count,
                    "count_check": manifest.count_check.status,
                    "key_unique": manifest.key_unique,
                }
            sources.append(
                {
                    "id": source.id,
                    "name": source.name,
                    "publisher": source.publisher,
                    "published_records": source.expected_records,
                    "published_records_source": source.expected_records_source,
                    "measured": measured,
                }
            )
        return {"sources": sources}

    def risk_engine_check(self) -> dict[str, Any]:
        """Reproduce every published South Asia chart cell (cached after the first call)."""
        if self._risk_check is None:
            self._risk_check = self._compute_risk_check()
        return self._risk_check

    def _compute_risk_check(self) -> dict[str, Any]:
        charts = json.loads((self.settings.project_root / CHARTS_FILE).read_text(encoding="utf-8"))
        rep = self.engine.config.chart_representative_values
        summary: dict[str, Any] = {"source": charts["source"], "region": charts["region"]}
        for model in ("laboratory", "non_laboratory"):
            matched = 0
            for cell in charts[model]:
                values: dict[str, Any] = {
                    "age": int(cell["age_band"][:2]) + rep.age_offset_from_band_start,
                    "sex": cell["sex"],
                    "smoker": cell["smoker"],
                    "sbp": rep.sbp[cell["sbp_band"]],
                }
                if model == "laboratory":
                    values["total_cholesterol_mmol"] = rep.total_cholesterol_mmol[cell["chol_band"]]
                    values["diabetes"] = cell["diabetes"]
                else:
                    values["bmi"] = rep.bmi[cell["bmi_band"]]
                result = self.engine.compute_risk(RiskInput(**values), model)
                matched += result.risk_percent == cell["risk_percent"]
            summary[model] = {"cells": len(charts[model]), "reproduced": matched}
        return summary
