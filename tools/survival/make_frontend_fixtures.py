"""Write frontend/tests/fixtures/survival_*.json from a SYNTHETIC project
(tests/survival/synthetic.py): made-up people, never NHANES. They only pin the report shapes
the Model & Data page renders."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from tests.survival.synthetic import people, project  # noqa: E402

from heartguard.config.survival_config import load_survival_config  # noqa: E402
from heartguard.survival.harmonise import Counts, survey_summary  # noqa: E402
from heartguard.survival.model import evaluate, external, recalibrate_india, train  # noqa: E402

OUT = REPO / "frontend" / "tests" / "fixtures"


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        settings = project(Path(tmp), n=3000, india=True)
        config = load_survival_config(settings)
        surveys: dict[str, Any] = {}
        summary: dict[str, Any] = {"follow_up_end": "2019-12-31", "surveys": surveys}
        for name, seed in (("nhanes", 1), ("nhanes3", 2)):
            table = people(3000, seed, name)
            steps = [
                ("In the survey files", len(table) + 40),
                ("No prior heart disease or stroke", len(table)),
            ]
            surveys[name] = survey_summary(table, Counts(name, steps), config)
        reports: dict[str, dict[str, Any]] = {"counts": summary}
        for fs in ("laboratory", "office"):
            reports[f"models_{fs}"] = train(settings, "heart", fs)
            reports[f"evaluation_{fs}"] = evaluate(settings, "heart", fs)
            reports[f"external_{fs}"] = external(settings, "heart", fs)
        reports["india"] = recalibrate_india(settings)
    for name, report in reports.items():
        report["SYNTHETIC"] = "made-up people from tests/survival/synthetic.py, not NHANES"
        path = OUT / f"survival_{name}.json"
        path.write_text(json.dumps(report, indent=1, default=str) + "\n", "utf-8")
        print("wrote", OUT / f"survival_{name}.json")


if __name__ == "__main__":
    main()
