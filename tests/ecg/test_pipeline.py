import json
import shutil
import struct
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from scipy.signal import filtfilt

from heartguard.api.app import create_app
from heartguard.config import load_settings
from heartguard.config.ecg_config import load_ecg_config
from heartguard.ecg import model, signal, sources

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "android/app/src/main/assets"
CONFIG = load_ecg_config(load_settings(ROOT))
VECTORS = json.loads((ROOT / "tests/fixtures/ecg/vectors.json").read_text())


def test_readers() -> None:
    assert sources.decode_212(bytes([255, 143, 0]), 2).tolist() == [[-1, -2048]]
    raw = (
        struct.pack("<HH", 28 * 1024 + 10, 63 * 1024 + 2) + b"(N" + struct.pack("<HH", 1024 + 15, 0)
    )
    notes = sources.decode_annotations(raw)
    assert notes[0].aux == "(N" and notes[1].sample == 25
    assert sources.rhythm_label("(P") is None
    assert sources.rhythm_label("(AFIB") == "A"


def test_filter_and_rhythm() -> None:
    s = CONFIG.signal
    f = signal.design_filter(s)
    t = np.arange(s.samples)
    for gaps, regular in [([250] * 28, True), ([150, 300, 190, 360] * 7, False)]:
        x = sum(np.exp(-(((t - p) / 5) ** 2)) for p in np.cumsum(gaps)) + 0.01 * np.sin(t / 35)
        np.testing.assert_allclose(signal.filtfilt(f, x), filtfilt(f.b, f.a, x), atol=1e-8)
        result = signal.process(x, s, f)
        assert result.features and len(result.peaks) == 28
        assert (result.features["rr_cv"] < 0.02) == regular
    with pytest.raises(ValueError):
        type(s).model_validate(s.model_dump() | {"bandpass_hz": [40, 150]})


def test_vectors_and_api(tmp_path: Path) -> None:
    shutil.copytree(ROOT / "configs", tmp_path / "configs")
    settings = load_settings(tmp_path, environ={})
    url = "/api/iot/ecg"
    assert TestClient(create_app(settings)).post(url, json={"samples": [0]}).status_code == 503
    path = model.export_path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(ASSETS / "ecg_model.json", path)
    export = json.loads(path.read_text())
    client = TestClient(create_app(settings))
    for v in VECTORS:
        result = model.classify_recording(export, v["samples"])
        assert result["class"] == v["expected"]
        response = client.post(url, json={"samples": v["samples"]})
        assert response.json()["class"] == result["class"]
        assert "samples" not in response.text and "features" not in response.text
    for samples, reason in [([0], "short"), ([2048] * 7500, "flat")]:
        assert client.post(url, json={"samples": samples}).json()["reason"] == reason
    for invalid in [[-1], [4096], [1.5], [], [0] * 7501]:
        assert client.post(url, json={"samples": invalid}).status_code == 422
    assert client.post(url, content=b"x" * 65537).status_code == 413


def test_best_round_and_missing_branch() -> None:
    import pandas as pd

    rng = np.random.default_rng(2)
    df = pd.DataFrame(rng.normal(size=(400, len(signal.FEATURES))), columns=signal.FEATURES)
    df.loc[::3, "rr_mean"] = np.nan
    df["label"] = list(CONFIG.classes) * 100
    df["split"] = model.assign_split(df, CONFIG)
    assert df.split.value_counts().to_dict() == {"train": 280, "validation": 40, "test": 80}
    val = df[df.split == "validation"]
    tree = model.train_trees(df, CONFIG)
    exported = model.build_export(tree, CONFIG, val)
    assert len(exported["trees"]) == 4 * (tree.best_iteration + 1)
    replay = [
        list(model.export_classify(exported, row)["probabilities"].values())
        for row in val.to_dict("records")
    ]
    np.testing.assert_allclose(
        replay, tree.predict_proba(val[list(signal.FEATURES)].to_numpy()), atol=1e-5
    )


def test_truncated_input_rejected() -> None:
    from heartguard.errors import IngestionError

    with pytest.raises(IngestionError):
        sources.decode_212(b"ab", 2)
    with pytest.raises(IngestionError):
        sources.decode_annotations(struct.pack("<H", 59 * 1024))
