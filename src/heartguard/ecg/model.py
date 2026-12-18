"""Train, check and export the P20 ECG rhythm model (T-20.3, T-20.4; docs/02 §13.3-13.5).

The deployed model is gradient-boosted trees on the features in ``signal.py``. It is exported as
plain JSON (filter, detector settings, trees) that the server and the phone evaluate with the same
arithmetic: a tree goes left when float32(feature) < float32(split), a missing feature follows the
tree's default branch, and the class scores are a softmax over the summed leaves.

A small 1D-CNN on the raw trace (``cnn.py``) is trained on the same split as a comparator only.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import train_test_split

from heartguard.config import Settings
from heartguard.config.ecg_config import CLASSES, EcgConfig
from heartguard.ecg import signal as sig
from heartguard.ecg import sources
from heartguard.errors import IngestionError

ARTIFACT_DIR = "ecg"
EXPORT_FORMAT = 1
LABEL = "Possible irregular heart rhythm check (30-second single-lead ECG)"
# Wording shown to people (D-59): never a diagnosis, never an emergency on its own.
MESSAGES = {
    "N": "No irregular rhythm found in this 30-second recording. This is not a diagnosis: "
    "if you feel unwell, see a doctor.",
    "A": "Possible irregular rhythm. See a doctor. This is not a diagnosis.",
    "O": "Possible irregular rhythm. See a doctor. This is not a diagnosis.",
    "~": "Too noisy to read. Sit still, check the pads and record again.",
}
REFUSED = {
    "short": "Recording too short. Record again for the full 30 seconds.",
    "flat": "No signal. Check the pads and the cable, then record again.",
}
CAVEAT = (
    "A screening check from one 30-second single-lead recording, trained on PhysioNet data. "
    "It can miss problems and can be wrong. It is not a diagnosis and not an emergency alert."
)


def processed_dir(data_dir: Path) -> Path:
    return data_dir / "processed" / "ecg"


def reports_dir(settings: Settings) -> Path:
    return settings.reports_dir / "ecg"


def artifact_dir(settings: Settings) -> Path:
    return settings.artifact_dir / ARTIFACT_DIR


def export_path(settings: Settings) -> Path:
    return artifact_dir(settings) / "ecg_model.json"


# --- features ----------------------------------------------------------------------------------


def cinc_features(config: EcgConfig, data_dir: Path) -> pd.DataFrame:
    """One row per CinC 2017 recording: record, label, seconds, features."""
    f = sig.design_filter(config.signal)
    rows: list[dict[str, Any]] = []
    for record, label in sources.cinc_labels(data_dir).itertuples(index=False):
        x = sig.prepare(sources.read_cinc(data_dir, record), sources.CINC_FS, config.signal)
        p = sig.process(x, config.signal, f)
        rows.append(
            {"record": record, "label": label, "seconds": len(x) / config.signal.fs}
            | dict(zip(sig.FEATURES, sig.feature_row(p), strict=True))
        )
    return pd.DataFrame(rows)


def assign_split(df: pd.DataFrame, config: EcgConfig) -> pd.Series:
    """Stratified 70/10/20 by class. CinC 2017 gives no person IDs, so a person with two
    recordings may fall on both sides (a stated limitation; the MIT-BIH checks are per person)."""
    fr = config.split.fractions
    idx = np.arange(len(df))
    rest, test = train_test_split(
        idx, test_size=fr["test"], stratify=df["label"], random_state=config.split.seed
    )
    train, val = train_test_split(
        rest,
        test_size=round(fr["validation"] / (fr["train"] + fr["validation"]), 14),
        stratify=df["label"].iloc[rest],
        random_state=config.split.seed + 1,
    )
    out = pd.Series("", index=df.index, dtype=object)
    out.iloc[train], out.iloc[val], out.iloc[test] = "train", "validation", "test"
    return out


def prepare_dataset(settings: Settings, config: EcgConfig) -> pd.DataFrame:
    df = cinc_features(config, settings.data_dir)
    df["split"] = assign_split(df, config)
    out = processed_dir(settings.data_dir)
    out.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out / "cinc2017_features.parquet", index=False)
    counts = (
        df.groupby(["split", "label"]).size().unstack(fill_value=0).reindex(columns=list(CLASSES))
    )
    report = {
        "generated": _now(),
        "source": "PhysioNet/CinC Challenge 2017 training set (REFERENCE-v3)",
        "licence": "Open Data Commons Attribution License v1.0",
        "records": len(df),
        "by_class": {c: int((df["label"] == c).sum()) for c in CLASSES},
        "by_split": {s: {c: int(counts.loc[s, c]) for c in CLASSES} for s in counts.index},
        "seconds": {
            "min": float(df["seconds"].min()),
            "median": float(df["seconds"].median()),
            "max": float(df["seconds"].max()),
        },
        "missing_rhythm_features": int(df["rr_mean"].isna().sum()),
    }
    _write_json(reports_dir(settings) / "counts.json", report)
    return df


def load_dataset(settings: Settings) -> pd.DataFrame:
    path = processed_dir(settings.data_dir) / "cinc2017_features.parquet"
    if not path.is_file():
        raise IngestionError(f"{path} is missing; run `heartguard ecg prepare`")
    return pd.read_parquet(path)


# --- metrics -----------------------------------------------------------------------------------


def challenge_f1(y_true: list[str] | NDArray[Any], y_pred: list[str] | NDArray[Any]) -> float:
    """PhysioNet 2017 score: mean F1 of N, A and O (the noise class is not scored)."""
    f1 = f1_score(y_true, y_pred, labels=["N", "A", "O"], average=None, zero_division=0)
    return float(np.mean(f1))


def metrics(y_true: NDArray[Any], y_pred: NDArray[Any]) -> dict[str, Any]:
    per = f1_score(y_true, y_pred, labels=list(CLASSES), average=None, zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=list(CLASSES))
    return {
        "n": len(y_true),
        "challenge_f1": challenge_f1(y_true, y_pred),
        "f1": {c: float(v) for c, v in zip(CLASSES, per, strict=True)},
        "accuracy": float(np.mean(y_true == y_pred)),
        "confusion": {"labels": list(CLASSES), "rows_true_cols_pred": cm.tolist()},
    }


def bootstrap_ci(
    y_true: NDArray[Any], y_pred: NDArray[Any], n: int, seed: int
) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(n):
        i = rng.integers(0, len(y_true), len(y_true))
        scores.append(challenge_f1(y_true[i], y_pred[i]))
    lo, hi = np.percentile(scores, [2.5, 97.5])
    return float(lo), float(hi)


# --- gradient-boosted trees --------------------------------------------------------------------


def _xy(df: pd.DataFrame) -> tuple[NDArray[np.float32], NDArray[np.int64]]:
    x = df[list(sig.FEATURES)].to_numpy(dtype=np.float32)
    y = df["label"].map({c: i for i, c in enumerate(CLASSES)}).to_numpy(dtype=np.int64)
    return x, y


def train_trees(df: pd.DataFrame, config: EcgConfig) -> Any:
    import xgboost as xgb

    params = dict(config.candidates["xgboost"])
    train, val = df[df["split"] == "train"], df[df["split"] == "validation"]
    x, y = _xy(train)
    xv, yv = _xy(val)
    # balanced weights: each class counts as much as the others overall
    counts = np.bincount(y, minlength=len(CLASSES))
    w = (len(y) / (len(CLASSES) * counts))[y]
    model = xgb.XGBClassifier(
        objective="multi:softprob",
        num_class=len(CLASSES),
        tree_method="exact",
        eval_metric="mlogloss",
        early_stopping_rounds=40,
        random_state=config.split.seed,
        n_jobs=4,
        **params,
    )
    model.fit(x, y, sample_weight=w, eval_set=[(xv, yv)], verbose=False)
    return model


def predict_trees(model: Any, df: pd.DataFrame) -> NDArray[Any]:
    x, _ = _xy(df)
    return np.asarray(np.array(CLASSES)[np.argmax(model.predict_proba(x), axis=1)])


def tree_importance(model: Any) -> dict[str, float]:
    gain = model.get_booster().get_score(importance_type="gain")
    total = sum(gain.values()) or 1.0
    return {name: round(gain.get(f"f{i}", 0.0) / total, 4) for i, name in enumerate(sig.FEATURES)}


# --- export (what the server and the phone run) -------------------------------------------------


def export_trees(model: Any) -> list[dict[str, Any]]:
    """Trees as flat arrays (leaf values sit in ``value`` where ``left`` is -1)."""
    booster = model.get_booster()[: model.best_iteration + 1]
    dump = json.loads(booster.save_raw("json").decode("utf-8"))
    gbtree = dump["learner"]["gradient_booster"]["model"]
    trees = []
    for tree, cls in zip(gbtree["trees"], gbtree["tree_info"], strict=True):
        left = [int(v) for v in tree["left_children"]]
        trees.append(
            {
                "class": int(cls),
                "left": left,
                "right": [int(v) for v in tree["right_children"]],
                "feature": [int(v) for v in tree["split_indices"]],
                # leaves keep their value in split_conditions
                "value": [float(np.float32(v)) for v in tree["split_conditions"]],
                "default_left": [bool(v) for v in tree["default_left"]],
            }
        )
    return trees


def tree_margins(trees: list[dict[str, Any]], x: list[float], n_classes: int) -> list[float]:
    """Sum of leaf values per class for one feature row (NaN = missing)."""
    out = [0.0] * n_classes
    xf = [float(np.float32(v)) if not math.isnan(v) else math.nan for v in x]
    for t in trees:
        node = 0
        while t["left"][node] != -1:
            v = xf[t["feature"][node]]
            if math.isnan(v):
                node = t["left"][node] if t["default_left"][node] else t["right"][node]
            elif v < t["value"][node]:
                node = t["left"][node]
            else:
                node = t["right"][node]
        out[t["class"]] += t["value"][node]
    return out


def softmax(z: list[float]) -> list[float]:
    m = max(z)
    e = [math.exp(v - m) for v in z]
    s = sum(e)
    return [v / s for v in e]


def build_export(model: Any, config: EcgConfig, check: pd.DataFrame) -> dict[str, Any]:
    trees = export_trees(model)
    x, _ = _xy(check)
    # starting score per class: xgboost's raw margin minus our leaf sums, which must be constant
    margins = model.predict(x, output_margin=True)
    ours = np.array([tree_margins(trees, [float(v) for v in row], len(CLASSES)) for row in x])
    base = margins - ours
    if float(np.max(np.ptp(base, axis=0))) > 1e-4:
        raise RuntimeError("exported trees do not reproduce xgboost's scores")
    f = sig.design_filter(config.signal)
    s = config.signal
    return {
        "format": EXPORT_FORMAT,
        "version": datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + "-ecg-xgb",
        "label": LABEL,
        "classes": list(CLASSES),
        "class_names": dict(config.class_names),
        "messages": MESSAGES,
        "refused": REFUSED,
        "caveat": CAVEAT,
        "signal": {
            "fs": s.fs,
            "seconds": s.seconds,
            "min_seconds": s.min_seconds,
            "integrate_seconds": s.integrate_seconds,
            "refractory_seconds": s.refractory_seconds,
            "threshold": s.threshold,
            "min_beats": s.min_beats,
            "block_seconds": sig.BLOCK_SECONDS,
            "refine_seconds": sig.REFINE_SECONDS,
            "pre_seconds": sig.PRE_SECONDS,
            "post_seconds": sig.POST_SECONDS,
            "p_end_seconds": sig.P_END_SECONDS,
            "noise_level": sig.NOISE_LEVEL,
            "noise_guard_seconds": sig.NOISE_GUARD_SECONDS,
            "low_corr": sig.LOW_CORR,
            "mad_scale": sig.MAD_SCALE,
        },
        "filter": {"b": f.b, "a": f.a, "zi": f.zi},
        "features": list(sig.FEATURES),
        "base_margin": [float(v) for v in np.mean(base, axis=0)],
        "trees": trees,
        "source": "PhysioNet/CinC Challenge 2017 (ODC-BY 1.0)",
    }


def _dmatrix(x: NDArray[np.float32]) -> Any:
    import xgboost as xgb

    return xgb.DMatrix(x, missing=np.nan)


def export_classify(model: dict[str, Any], features: dict[str, float]) -> dict[str, Any]:
    x = [features[k] for k in model["features"]]
    z = tree_margins(model["trees"], x, len(model["classes"]))
    z = [a + b for a, b in zip(z, model["base_margin"], strict=True)]
    p = softmax(z)
    k = int(np.argmax(p))
    return {
        "class": model["classes"][k],
        "probabilities": dict(zip(model["classes"], p, strict=True)),
    }


def signal_config_of(model: dict[str, Any]) -> Any:
    from heartguard.config.ecg_config import Signal

    s = model["signal"]
    return Signal(
        fs=s["fs"],
        seconds=s["seconds"],
        min_seconds=s["min_seconds"],
        bandpass_hz=(0.5, 40.0),  # only used to design the filter, which the export carries
        bandpass_order=2,
        integrate_seconds=s["integrate_seconds"],
        refractory_seconds=s["refractory_seconds"],
        threshold=s["threshold"],
        min_beats=s["min_beats"],
    )


def classify_recording(
    model: dict[str, Any], samples: list[float] | NDArray[Any]
) -> dict[str, Any]:
    """Whole path for a 250 Hz recording from the kit: checks, pipeline, trees, wording."""
    s = model["signal"]
    x = np.asarray(samples, dtype=np.float64)[: s["fs"] * s["seconds"]]
    if len(x) < s["fs"] * s["min_seconds"]:
        return {"state": "refused", "reason": "short", "message": model["refused"]["short"]}
    f = sig.Filter(b=model["filter"]["b"], a=model["filter"]["a"], zi=model["filter"]["zi"])
    p = sig.process(x, signal_config_of(model), f)
    if p.features is None:
        return {"state": "refused", "reason": "flat", "message": model["refused"]["flat"]}
    out = export_classify(model, p.features)
    return {
        "state": "ok",
        "class": out["class"],
        "class_name": model["class_names"][out["class"]],
        "irregular": out["class"] in ("A", "O"),
        "probabilities": out["probabilities"],
        "beats": len(p.peaks),
        "heart_rate": round(p.features["beats_per_min"]),
        "message": model["messages"][out["class"]],
        "features": p.features,
    }


# --- external checks: MIT-BIH, one person per record --------------------------------------------


def external_windows(config: EcgConfig, data_dir: Path) -> pd.DataFrame:
    f = sig.design_filter(config.signal)
    rows: list[dict[str, Any]] = []
    for db in ("mitdb", "afdb"):
        folder = sources.raw_dir(data_dir) / db
        for record in getattr(config.download, db).records:
            for w in sources.rhythm_windows(db, folder, record, config.signal.seconds):
                x = sig.prepare(w.samples, w.fs, config.signal)
                p = sig.process(x, config.signal, f)
                rows.append(
                    {
                        "database": db,
                        "record": record,
                        "start": w.start,
                        "label": w.label,
                        "rhythm": w.rhythm,
                    }
                    | dict(zip(sig.FEATURES, sig.feature_row(p), strict=True))
                )
    return pd.DataFrame(rows)


def af_check(y_true: NDArray[Any], y_pred: NDArray[Any]) -> dict[str, Any]:
    """AF versus everything else; a too-noisy answer counts as 'not flagged'."""
    t, p = y_true == "A", y_pred == "A"
    tp, fn = int(np.sum(t & p)), int(np.sum(t & ~p))
    tn, fp = int(np.sum(~t & ~p)), int(np.sum(~t & p))
    irregular_true = np.isin(y_true, ["A", "O"])
    irregular_pred = np.isin(y_pred, ["A", "O"])
    return {
        "windows": len(y_true),
        "af_windows": int(np.sum(t)),
        "af_sensitivity": tp / (tp + fn) if tp + fn else None,
        "af_specificity": tn / (tn + fp) if tn + fp else None,
        "irregular_sensitivity": float(np.mean(irregular_pred[irregular_true]))
        if irregular_true.any()
        else None,
        "normal_flagged": float(np.mean(irregular_pred[~irregular_true]))
        if (~irregular_true).any()
        else None,
        "noisy_answers": int(np.sum(y_pred == "~")),
    }


def external_report(windows: pd.DataFrame, pred: NDArray[Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"generated": _now(), "databases": {}}
    for db, part in windows.groupby("database"):
        mask = (windows["database"] == db).to_numpy()
        y = part["label"].to_numpy()
        p = pred[mask]
        per_record = []
        for rec, g in part.groupby("record"):
            m = (part["record"] == rec).to_numpy()
            per_record.append(
                {
                    "record": rec,
                    "windows": len(g),
                    "af_windows": int((g["label"] == "A").sum()),
                    "flagged_af": int((p[m] == "A").sum()),
                    "flagged_irregular": int(np.isin(p[m], ["A", "O"]).sum()),
                }
            )
        # MITDB header 202.hea identifies the same original tape as 201.
        groups = part["record"].replace({"202": "201"}) if db == "mitdb" else part["record"]
        per_subject = []
        for subject in sorted(groups.unique()):
            mask_subject = (groups == subject).to_numpy()
            per_subject.append({"id": subject, **af_check(y[mask_subject], p[mask_subject])})
        cm = confusion_matrix(y, p, labels=list(CLASSES))
        out["databases"][db] = {
            "records": int(part["record"].nunique()),
            "by_label": {c: int((y == c).sum()) for c in CLASSES},
            **af_check(y, p),
            "confusion": {"labels": list(CLASSES), "rows_true_cols_pred": cm.tolist()},
            "per_record": per_record,
            "per_subject": per_subject,
        }
    return out


def detector_check(config: EcgConfig, data_dir: Path) -> dict[str, Any]:
    """R-peak detector against the cardiologists' beat marks in MIT-BIH (150 ms tolerance)."""
    beat_codes = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 34, 35, 38}
    folder = sources.raw_dir(data_dir) / "mitdb"
    f = sig.design_filter(config.signal)
    tp = fn = fp = 0
    tol = int(0.15 * config.signal.fs)
    for record in config.download.mitdb.records:
        header, s = sources.read_signal(folder, record)
        notes = sources.decode_annotations((folder / f"{record}.atr").read_bytes())
        beats = np.array([a.sample for a in notes if a.code in beat_codes], dtype=np.float64)
        beats = np.round(beats * config.signal.fs / header.fs).astype(int)
        length = config.signal.samples
        x_all = sig.resample(s[:, 0], header.fs, config.signal.fs)
        for start in range(0, len(x_all) - length + 1, length):
            p = sig.process(x_all[start : start + length], config.signal, f)
            found = np.array(p.peaks) + start
            # ignore 1 s at each edge, where the filter and the window cut beats
            lo, hi = start + config.signal.fs, start + length - config.signal.fs
            truth = beats[(beats >= lo) & (beats < hi)]
            found = found[(found >= lo) & (found < hi)]
            used = np.zeros(len(found), dtype=bool)
            for b in truth:
                d = np.abs(found - b)
                j = int(np.argmin(d)) if len(d) else -1
                if j >= 0 and d[j] <= tol and not used[j]:
                    used[j] = True
                    tp += 1
                else:
                    fn += 1
            fp += int(np.sum(~used))
    return {
        "records": len(config.download.mitdb.records),
        "beats": tp + fn,
        "sensitivity": tp / (tp + fn),
        "positive_predictivity": tp / (tp + fp),
        "tolerance_ms": 150,
    }


# --- helpers -----------------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, default=_jsonable) + "\n", "utf-8")


def _jsonable(v: Any) -> Any:
    if isinstance(v, np.generic):
        return v.item()
    raise TypeError(type(v))


def write_json(path: Path, data: Any) -> None:
    _write_json(path, data)
