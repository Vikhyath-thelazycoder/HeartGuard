"""One ECG pipeline for training, the server and the phone (P20, T-20.2, docs/02 §13.2).

Every step is plain arithmetic so the Kotlin copy (``android/.../ecg/EcgModel.kt``) can repeat it
and the shared fixture ``tests/fixtures/ecg/vectors.json`` can check both sides:

1. bring the recording to the kit's rate (250 Hz; training data only, the kit already sends 250 Hz)
   and keep at most 30 s;
2. zero-phase Butterworth band-pass (forward, then backward; odd padding as in scipy ``filtfilt``);
3. robust scaling: subtract the median, divide by 1.4826 x the median absolute deviation, so raw
   ADC counts from the AD8232 and millivolts from PhysioNet look the same;
4. R-peak detection on the squared slope, averaged over 150 ms;
5. rhythm and beat-shape features (RR irregularity, P-wave size, beat-to-beat similarity, noise).

The features never use absolute amplitude, so the gain of the device does not matter.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import signal as sps

from heartguard.config.ecg_config import Signal

Array = NDArray[np.float64]

FEATURES = (
    "beats_per_min",
    "rr_mean",
    "rr_sd",
    "rr_cv",
    "rr_median",
    "rr_iqr",
    "rmssd",
    "pnn50",
    "frac_drr15",
    "frac_out20",
    "rr_range_ratio",
    "sd1",
    "sd2",
    "sd1_sd2",
    "corr_mean",
    "frac_corr_low",
    "p_ratio",
    "r_amp_cv",
    "kurtosis",
    "noise_frac",
)
MAD_SCALE = 1.4826
PRE_SECONDS = 0.25  # beat template window before the R peak
POST_SECONDS = 0.4  # and after it
P_END_SECONDS = 0.08  # P-wave window ends this long before R
REFINE_SECONDS = 0.075  # R-peak search either side of the energy peak
NOISE_LEVEL = 6.0  # robust units; big deflections away from beats count as noise
NOISE_GUARD_SECONDS = 0.1
LOW_CORR = 0.8
BLOCK_SECONDS = 2.0


@dataclass(frozen=True)
class Filter:
    b: list[float]
    a: list[float]
    zi: list[float]

    @property
    def padlen(self) -> int:
        return 3 * max(len(self.a), len(self.b))


def design_filter(config: Signal) -> Filter:
    lo, hi = config.bandpass_hz
    nyq = config.fs / 2
    b, a = sps.butter(config.bandpass_order, [lo / nyq, hi / nyq], btype="band")
    zi = sps.lfilter_zi(b, a)
    return Filter(b=[float(v) for v in b], a=[float(v) for v in a], zi=[float(v) for v in zi])


def resample(x: NDArray[Any], fs_in: int, fs_out: int) -> Array:
    """Polyphase resampling (training data only: 300 Hz CinC, 360 Hz MIT-BIH)."""
    x = np.asarray(x, dtype=np.float64)
    if fs_in == fs_out:
        return x
    g = math.gcd(fs_in, fs_out)
    return np.asarray(sps.resample_poly(x, fs_out // g, fs_in // g), dtype=np.float64)


def filtfilt(f: Filter, x: Array) -> Array:
    """Same as ``scipy.signal.filtfilt(b, a, x)`` with its default odd padding, written out so the
    phone can repeat it step by step."""
    n = f.padlen
    if len(x) <= n:
        raise ValueError(f"need more than {n} samples to filter")
    b, a, zi = np.array(f.b), np.array(f.a), np.array(f.zi)
    ext = np.concatenate([2 * x[0] - x[n:0:-1], x, 2 * x[-1] - x[-2 : -n - 2 : -1]])
    y, _ = sps.lfilter(b, a, ext, zi=zi * ext[0])
    y = y[::-1]
    y, _ = sps.lfilter(b, a, y, zi=zi * y[0])
    return np.asarray(y[::-1][n:-n], dtype=np.float64)


def robust_scale(y: Array) -> Array | None:
    """(y - median) / (1.4826 MAD). None for a flat line (leads off, nothing to read)."""
    med = float(np.median(y))
    mad = float(np.median(np.abs(y - med))) * MAD_SCALE
    if not mad > 1e-9:
        return None
    return (y - med) / mad


def percentile(values: Array, q: float) -> float:
    """numpy's default (linear) percentile, spelled out for the Kotlin copy."""
    s = np.sort(values)
    pos = q / 100 * (len(s) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(s) - 1)
    return float(s[lo] + (s[hi] - s[lo]) * (pos - lo))


def energy(y: Array, fs: int, integrate_seconds: float) -> Array:
    """Squared slope averaged over a centred window of w samples (sum / w; shorter at the ends)."""
    d = np.concatenate([[0.0], np.diff(y)])
    e = d * d
    w = int(integrate_seconds * fs + 0.5)
    h = w // 2
    c = np.concatenate([[0.0], np.cumsum(e)])
    idx = np.arange(len(e))
    lo = np.maximum(idx - h, 0)
    hi = np.minimum(idx + h + 1, len(e))
    return np.asarray((c[hi] - c[lo]) / w, dtype=np.float64)


def block_level(m: Array, fs: int) -> float:
    """Median of the largest energy in each whole 2-second block: the typical beat, untouched by a
    few big movement spikes. A 2-second block holds a beat down to 30 beats per minute."""
    size = int(BLOCK_SECONDS * fs)
    blocks = max(len(m) // size, 1)
    return float(np.median([np.max(m[k * size : (k + 1) * size]) for k in range(blocks)]))


def detect_r_peaks(y: Array, config: Signal) -> list[int]:
    """R-peak sample indices in the scaled, filtered signal."""
    fs = config.fs
    m = energy(y, fs, config.integrate_seconds)
    thr = config.threshold * block_level(m, fs)
    refractory = int(config.refractory_seconds * fs)
    # local maxima of the energy above the threshold (first sample of a flat top)
    inner = (m[1:-1] > m[:-2]) & (m[1:-1] >= m[2:]) & (m[1:-1] >= thr)
    candidates = (np.flatnonzero(inner) + 1).tolist()
    picked: list[int] = []
    for i in candidates:
        if picked and i - picked[-1] < refractory:
            if m[i] > m[picked[-1]]:
                picked[-1] = i
            continue
        picked.append(i)
    # move each one to the largest |y| nearby (first sample on ties), then keep spacing
    r = int(REFINE_SECONDS * fs)
    peaks: list[int] = []
    a = np.abs(y)
    for i in picked:
        lo, hi = max(0, i - r), min(len(y), i + r + 1)
        p = lo + int(np.argmax(a[lo:hi]))
        if peaks and p - peaks[-1] < refractory:
            continue
        peaks.append(p)
    return peaks


def _nan_features() -> dict[str, float]:
    return dict.fromkeys(FEATURES, math.nan)


def rhythm_features(peaks: list[int], fs: int, n_samples: int, min_beats: int) -> dict[str, float]:
    out = _nan_features()
    out["beats_per_min"] = len(peaks) / (n_samples / fs) * 60
    if len(peaks) < min_beats:
        return out
    rr = np.diff(np.array(peaks, dtype=np.float64)) / fs
    drr = np.diff(rr)
    mean = float(np.mean(rr))
    sd = float(np.std(rr))
    med = float(np.median(rr))
    out |= {
        "rr_mean": mean,
        "rr_sd": sd,
        "rr_cv": sd / mean,
        "rr_median": med,
        "rr_iqr": percentile(rr, 75) - percentile(rr, 25),
        "rmssd": float(math.sqrt(np.mean(drr * drr))),
        "pnn50": float(np.mean(np.abs(drr) > 0.05)),
        "frac_drr15": float(np.mean(np.abs(drr) > 0.15 * rr[:-1])),
        "frac_out20": float(np.mean(np.abs(rr - med) > 0.2 * med)),
        "rr_range_ratio": float(np.max(rr) / np.min(rr)),
    }
    var_d = float(np.var(drr))
    sd1 = math.sqrt(var_d / 2)
    sd2 = math.sqrt(max(2 * float(np.var(rr)) - var_d / 2, 0.0))
    out |= {"sd1": sd1, "sd2": sd2, "sd1_sd2": sd1 / sd2 if sd2 > 1e-9 else math.nan}
    return out


def _corr(u: Array, v: Array) -> float:
    du, dv = u - np.mean(u), v - np.mean(v)
    den = math.sqrt(float(np.sum(du * du)) * float(np.sum(dv * dv)))
    return float(np.sum(du * dv)) / den if den > 1e-12 else 0.0


def beat_features(y: Array, peaks: list[int], fs: int, min_beats: int) -> dict[str, float]:
    out: dict[str, float] = {}
    pre, post = int(PRE_SECONDS * fs), int(POST_SECONDS * fs)
    kept = [p for p in peaks if p - pre >= 0 and p + post < len(y)]
    # kurtosis and noise use the whole recording
    z = (y - np.mean(y)) / max(float(np.std(y)), 1e-12)
    out["kurtosis"] = float(np.mean(z**4))
    near = np.zeros(len(y), dtype=bool)
    g = int(NOISE_GUARD_SECONDS * fs)
    for p in peaks:
        near[max(0, p - g) : p + g + 1] = True
    out["noise_frac"] = float(np.mean((np.abs(y) > NOISE_LEVEL) & ~near))
    if len(kept) < min_beats:
        return out | {k: math.nan for k in ("corr_mean", "frac_corr_low", "p_ratio", "r_amp_cv")}
    beats = np.stack([y[p - pre : p + post + 1] for p in kept])
    template = np.median(beats, axis=0)
    sign = -1.0 if template[pre] < 0 else 1.0
    beats, template = beats * sign, template * sign
    corrs = np.array([_corr(b, template) for b in beats])
    r_amp = template[pre] - float(np.min(template))
    p_win = template[: pre - int(P_END_SECONDS * fs) + 1]
    amps = beats[:, pre]
    amp_mean = float(np.mean(amps))
    out |= {
        "corr_mean": float(np.mean(corrs)),
        "frac_corr_low": float(np.mean(corrs < LOW_CORR)),
        "p_ratio": float(np.max(p_win) - np.min(p_win)) / r_amp if r_amp > 1e-9 else math.nan,
        "r_amp_cv": float(np.std(amps)) / amp_mean if amp_mean > 1e-9 else math.nan,
    }
    return out


@dataclass(frozen=True)
class Processed:
    """A recording after the pipeline. ``features`` is None when the trace is a flat line."""

    scaled: Array | None
    peaks: list[int]
    features: dict[str, float] | None


def prepare(x: NDArray[Any], fs_in: int, config: Signal) -> Array:
    """Resample to the kit's rate and keep the first ``seconds`` of the recording."""
    return resample(x, fs_in, config.fs)[: config.samples]


def process(x: Array, config: Signal, f: Filter) -> Processed:
    """Filter, scale, find beats and compute features for a 250 Hz recording."""
    y = robust_scale(filtfilt(f, np.asarray(x, dtype=np.float64)))
    if y is None:
        return Processed(scaled=None, peaks=[], features=None)
    peaks = detect_r_peaks(y, config)
    feats = rhythm_features(peaks, config.fs, len(y), config.min_beats)
    feats |= beat_features(y, peaks, config.fs, config.min_beats)
    return Processed(scaled=y, peaks=peaks, features={k: feats[k] for k in FEATURES})


def feature_row(processed: Processed) -> list[float]:
    feats = processed.features or _nan_features()
    return [feats[k] for k in FEATURES]
