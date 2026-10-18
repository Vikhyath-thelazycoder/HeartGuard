"""Reproducibility check (T-10.7, NFR-REP-01, Gate J).

  snapshot  record the fingerprint of the current pipeline outputs
            -> reports/reproducibility/baseline.json
  compare   fingerprint the outputs again (after a clean re-run from the raw files)
            and compare with a baseline: hashes and split ids must be identical,
            metrics within 1e-6. Writes reports/reproducibility/result.md.

Run from the project root, e.g. in a clean clone after re-running the pipeline:
  .venv/bin/python tools/reproducibility/check.py compare --baseline /path/to/baseline.json

Only hashes, ids and aggregate metrics are recorded — never survey rows.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import yaml

TOLERANCE = 1e-6
OUT = Path("reports") / "reproducibility"


def _read(path: Path) -> dict[str, Any]:
    return dict(json.loads(path.read_text("utf-8")))


def fingerprint(root: Path) -> dict[str, Any]:
    exact: dict[str, Any] = {}
    for record in sorted((root / "data" / "raw").glob("*/*/SOURCE.json")):
        exact[f"source {record.parent.name} sha256"] = _read(record)["sha256"]
    for manifest in sorted((root / "data" / "interim").glob("*_extract.json")):
        m = _read(manifest)
        exact[f"extract {m['source_id']} sha256"] = m["output_sha256"]
        exact[f"extract {m['source_id']} rows"] = m["row_count"]
    cleaning = _read(root / "data" / "processed" / "cleaning_manifest.json")
    exact["model frame sha256"] = cleaning["output_sha256"]
    exact["model frame rows"] = cleaning["retained_rows"]
    split = _read(root / "data" / "processed" / "split_manifest.json")
    exact["split id"] = split["split_id"]
    exact["held-out states"] = list(split["heldout_states"])
    selected = yaml.safe_load((root / "configs" / "model_config.yaml").read_text("utf-8"))[
        "selected_model"
    ]
    exact["selected model"] = selected["name"]
    exact["selected params"] = selected["params"]

    metrics: dict[str, float] = {"selection cv log loss": float(selected["cv_log_loss"])}
    active = (root / "artifacts" / "models" / "ACTIVE").read_text("utf-8").strip()
    model = _read(root / "artifacts" / "models" / active / "manifest.json")
    exact["calibration method"] = model["calibration"]["method"]
    evaluation = _read(root / "reports" / "final_evaluation" / active / "evaluation.json")
    exact["test rows"] = evaluation["test_rows"]
    exact["test positives"] = evaluation["test_positives"]
    for metric in evaluation["metrics"]:
        metrics[f"test {metric['name']}"] = float(metric["value"])
    held = evaluation.get("heldout_states") or {}
    if held.get("metrics", {}).get("roc_auc") is not None:
        metrics["held-out states ROC-AUC"] = float(held["metrics"]["roc_auc"])
    return {"model_version": active, "exact": exact, "metrics": metrics}


def compare(baseline: dict[str, Any], current: dict[str, Any]) -> list[tuple[str, Any, Any, bool]]:
    rows = []
    for key, old in baseline["exact"].items():
        new = current["exact"].get(key)
        rows.append((key, old, new, old == new))
    for key, old in baseline["metrics"].items():
        new = current["metrics"].get(key)
        ok = new is not None and math.isclose(old, new, rel_tol=0.0, abs_tol=TOLERANCE)
        rows.append((key, old, new, ok))
    return rows


def _markdown(baseline: dict[str, Any], current: dict[str, Any], rows: list[Any]) -> str:
    passed = all(r[3] for r in rows)
    lines = [
        "# Reproducibility check (T-10.7, NFR-REP-01)",
        "",
        f"Baseline model {baseline['model_version']} · re-run model {current['model_version']}",
        f"Rule: hashes, ids and counts identical; metrics within {TOLERANCE:g}.",
        "",
        f"**Result: {'REPRODUCED' if passed else 'NOT REPRODUCED'}**",
        "",
        "| Item | Baseline | Re-run | Match |",
        "|---|---|---|---|",
        *(f"| {k} | `{o}` | `{n}` | {'yes' if ok else '**no**'} |" for k, o, n, ok in rows),
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("snapshot")
    cmp = sub.add_parser("compare")
    cmp.add_argument("--baseline", type=Path, default=OUT / "baseline.json")
    args = parser.parse_args(argv)
    root = Path.cwd()
    (root / OUT).mkdir(parents=True, exist_ok=True)
    current = fingerprint(root)
    if args.command == "snapshot":
        (root / OUT / "baseline.json").write_text(json.dumps(current, indent=2) + "\n", "utf-8")
        print(f"baseline for {current['model_version']} -> {OUT / 'baseline.json'}")
        print(f"  {len(current['exact'])} exact items, {len(current['metrics'])} metrics")
        return 0
    baseline = _read(args.baseline)
    rows = compare(baseline, current)
    report = _markdown(baseline, current, rows)
    (root / OUT / "result.md").write_text(report, "utf-8")
    print(report)
    return 0 if all(r[3] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
