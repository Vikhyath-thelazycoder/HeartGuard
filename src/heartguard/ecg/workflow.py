"""Reproducible ECG workflow. Test evaluation is a separate, single-use action."""

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from heartguard.config import Settings
from heartguard.config.ecg_config import load_ecg_config
from heartguard.ecg import model as m
from heartguard.ecg import signal, sources


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def run(settings: Settings, command: str) -> None:
    config = load_ecg_config(settings)
    root = m.artifact_dir(settings)
    root.mkdir(parents=True, exist_ok=True)
    report = m.reports_dir(settings)
    report.mkdir(parents=True, exist_ok=True)
    if command == "download":
        sources.download(config, settings.data_dir)
        return
    if command == "prepare":
        m.prepare_dataset(settings, config)
        return
    import xgboost as xgb

    checkpoint = root / "trees.ubj"
    evaluation = report / "evaluation.json"
    if command == "train":
        import subprocess
        import sys

        if evaluation.exists():
            raise RuntimeError("Test already evaluated. Use a new study for retraining.")
        df = m.load_dataset(settings)
        tree = m.train_trees(df, config)
        val = df[df.split == "validation"]
        export = m.build_export(tree, config, val)
        pred = m.predict_trees(tree, val)
        replay = [m.export_classify(export, row)["class"] for row in val.to_dict("records")]
        np.testing.assert_array_equal(pred, replay)
        tree.save_model(checkpoint)
        m.write_json(m.export_path(settings), export)
        subprocess.run(  # noqa: S603 - fixed module in this interpreter
            [sys.executable, "-m", "heartguard.ecg.cnn", str(settings.project_root)], check=True
        )
        cnn = read(root / "cnn_validation.json")
        m.write_json(
            report / "model_comparison.json",
            {
                "xgboost": m.metrics(val.label.to_numpy(), pred),
                "cnn": cnn,
                "rounds": tree.best_iteration + 1,
                "sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
            },
        )
        return
    tree = xgb.XGBClassifier()
    tree.load_model(checkpoint)
    if command == "external":
        windows = m.external_windows(config, settings.data_dir)
        m.write_json(
            report / "external.json", m.external_report(windows, m.predict_trees(tree, windows))
        )
        m.write_json(report / "detector.json", m.detector_check(config, settings.data_dir))
        return
    comparison = read(report / "model_comparison.json")
    if comparison["sha256"] != hashlib.sha256(checkpoint.read_bytes()).hexdigest():
        raise RuntimeError("Checkpoint changed")
    if command == "evaluate":
        with evaluation.open("x") as out:
            df = m.load_dataset(settings)
            test = df[df.split == "test"]
            y = test.label.to_numpy()
            p = m.predict_trees(tree, test)
            json.dump(
                dict(
                    m.metrics(y, p),
                    ci=m.bootstrap_ci(y, p, config.evaluation.bootstrap, config.evaluation.seed),
                    sha256=comparison["sha256"],
                ),
                out,
                indent=2,
            )
        return
    if command != "export":
        raise ValueError(command)
    export = read(m.export_path(settings))
    assets = settings.project_root / "android/app/src/main/assets"
    (assets / "ecg_model.json").write_text(json.dumps(export, separators=(",", ":")))
    df = m.load_dataset(settings)
    vectors = []
    for label in ("N", "A"):
        for record in df[(df.split == "train") & (df.label == label) & (df.seconds >= 30)].record:
            x = signal.prepare(
                sources.read_cinc(settings.data_dir, record), sources.CINC_FS, config.signal
            )
            samples = np.clip(np.rint(x * 0.5 + 2048), 0, 4095).astype(int).tolist()
            result = m.classify_recording(export, samples)
            if result.get("class") == label:
                vectors.append(
                    dict(
                        record=record,
                        samples=samples,
                        expected=label,
                        features=[
                            v if math.isfinite(v) else None for v in result["features"].values()
                        ],
                    )
                )
                break
    if len(vectors) != 2:
        raise RuntimeError("Missing demo recording")
    m.write_json(assets / "ecg_demo.json", vectors)
    m.write_json(settings.project_root / "tests/fixtures/ecg/vectors.json", vectors)
