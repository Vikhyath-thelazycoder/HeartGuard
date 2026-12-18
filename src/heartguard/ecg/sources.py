"""PhysioNet ECG data for P20 (T-20.1, docs/02 §13.1): download and read, no extra libraries.

* PhysioNet/CinC Challenge 2017: 8,528 single-lead AliveCor recordings, 300 Hz, 9-61 s, labelled
  N (normal), A (atrial fibrillation), O (other rhythm), ~ (too noisy). Training and model choice.
* MIT-BIH Arrhythmia (48 records, 360 Hz) and MIT-BIH Atrial Fibrillation (23 records, 250 Hz):
  long Holter recordings with rhythm annotations, one person each. External checks only.

All three are Open Data Commons Attribution 1.0. Files stay under data/raw/ecg/ (gitignored).
The readers handle WFDB format 212 signals and MIT annotation files, which is all these use.
"""

from __future__ import annotations

import hashlib
import json
import ssl
import urllib.error
import urllib.request
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from scipy.io import loadmat

from heartguard.config.ecg_config import EcgConfig
from heartguard.errors import IngestionError

CINC_FS = 300
RHYTHM_CODE = 28  # MIT annotation code for a rhythm change; the aux text names the rhythm
SKIP, NUM, SUB, CHN, AUX = 59, 60, 61, 62, 63


def raw_dir(data_dir: Path) -> Path:
    return data_dir / "raw" / "ecg"


# --- downloads ---------------------------------------------------------------------------------


def _tls() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _fetch(url: str, context: ssl.SSLContext, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "heartguard-p20"})  # noqa: S310
    last: Exception | None = None
    for _ in range(3):  # PhysioNet sometimes drops long transfers
        try:
            with urllib.request.urlopen(request, timeout=timeout, context=context) as r:  # noqa: S310
                if "html" in r.headers.get("Content-Type", ""):
                    raise IngestionError(f"{url} returned a web page, not a data file")
                return bytes(r.read())
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = exc
    raise IngestionError(f"download failed for {url}: {last}")


def planned_downloads(config: EcgConfig) -> list[tuple[str, str]]:
    """(path under data/raw/ecg, URL) for every file P20 needs."""
    d = config.download
    out = [(f"cinc2017/{f}", f"{d.physionet}/{d.cinc2017.project}/{f}") for f in d.cinc2017.files]
    for name, project in (("mitdb", d.mitdb), ("afdb", d.afdb)):
        for rec in project.records:
            for ext in ("hea", "dat", "atr"):
                out.append((f"{name}/{rec}.{ext}", f"{d.physionet}/{project.project}/{rec}.{ext}"))
    return out


def published_sums(config: EcgConfig, context: ssl.SSLContext, timeout: float) -> dict[str, str]:
    """PhysioNet's own SHA-256 list for the two MIT-BIH projects, keyed like planned_downloads."""
    d = config.download
    sums: dict[str, str] = {}
    for name, project in (("mitdb", d.mitdb), ("afdb", d.afdb)):
        text = _fetch(f"{d.physionet}/{project.project}/SHA256SUMS.txt", context, timeout)
        for line in text.decode("utf-8").splitlines():
            parts = line.split()
            if len(parts) == 2:
                sums[f"{name}/{parts[1]}"] = parts[0]
    return sums


def download(config: EcgConfig, data_dir: Path, *, timeout: float = 300.0) -> dict[str, str]:
    """Fetch missing or damaged files (checked against PhysioNet's SHA-256 list where it has one),
    unpack the CinC zip, and write a manifest."""
    root = raw_dir(data_dir)
    context = _tls()
    sums = published_sums(config, context, timeout)
    manifest: dict[str, str] = {}
    for rel, url in planned_downloads(config):
        target = root / rel
        expected = sums.get(rel)
        if expected is None and rel.startswith(("mitdb/", "afdb/")):
            raise IngestionError(f"No published SHA-256 for {rel}")
        if target.is_file() and (expected is None or _sha256(target) == expected):
            manifest[rel] = _sha256(target)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        data = _fetch(url, context, timeout)
        if expected is not None and hashlib.sha256(data).hexdigest() != expected:
            raise IngestionError(f"{rel} does not match PhysioNet's SHA-256")
        part = target.with_suffix(target.suffix + ".part")
        part.write_bytes(data)
        part.rename(target)
        manifest[rel] = _sha256(target)
    zip_path = root / "cinc2017" / "training2017.zip"
    if not (root / "cinc2017" / "training2017" / "A00001.mat").is_file():
        with zipfile.ZipFile(zip_path) as z:
            for member in z.namelist():  # refuse paths that would leave the folder
                if member.startswith("/") or ".." in Path(member).parts:
                    raise IngestionError(f"unsafe path in {zip_path.name}: {member}")
            z.extractall(root / "cinc2017")
    (root / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", "utf-8")
    return manifest


# --- CinC 2017 ---------------------------------------------------------------------------------


def cinc_labels(data_dir: Path) -> pd.DataFrame:
    """record, label (N/A/O/~) from REFERENCE-v3.csv."""
    path = raw_dir(data_dir) / "cinc2017" / "REFERENCE-v3.csv"
    if not path.is_file():
        raise IngestionError(f"{path} is missing; run `heartguard ecg download`")
    return pd.read_csv(path, header=None, names=["record", "label"], dtype=str)


def read_cinc(data_dir: Path, record: str) -> NDArray[np.int16]:
    path = raw_dir(data_dir) / "cinc2017" / "training2017" / f"{record}.mat"
    return np.asarray(loadmat(path)["val"][0], dtype=np.int16)


# --- WFDB records (MIT-BIH) --------------------------------------------------------------------


@dataclass(frozen=True)
class Header:
    record: str
    n_signals: int
    fs: int
    n_samples: int
    formats: tuple[str, ...]
    names: tuple[str, ...]


def read_header(path: Path) -> Header:
    lines = [ln for ln in path.read_text("utf-8").splitlines() if ln and not ln.startswith("#")]
    first = lines[0].split()
    n_signals = int(first[1])
    fs = int(float(first[2].split("/")[0]))
    sig = [ln.split() for ln in lines[1 : 1 + n_signals]]
    return Header(
        record=first[0],
        n_signals=n_signals,
        fs=fs,
        n_samples=int(first[3]),
        formats=tuple(s[1] for s in sig),
        names=tuple(s[8] if len(s) > 8 else f"ch{i}" for i, s in enumerate(sig)),
    )


def decode_212(data: bytes, n_signals: int) -> NDArray[np.int16]:
    """Format 212: two 12-bit two's-complement samples in every 3 bytes, channels interleaved.
    Returns an array of shape (samples, n_signals)."""
    if len(data) % 3 or n_signals < 1:
        raise IngestionError("Invalid format 212 sample block")
    raw = np.frombuffer(data[: len(data) // 3 * 3], dtype=np.uint8).reshape(-1, 3).astype(np.int32)
    first = raw[:, 0] | ((raw[:, 1] & 0x0F) << 8)
    second = raw[:, 2] | ((raw[:, 1] & 0xF0) << 4)
    flat = np.empty(2 * len(raw), dtype=np.int32)
    flat[0::2], flat[1::2] = first, second
    flat[flat > 2047] -= 4096
    usable = len(flat) // n_signals * n_signals
    return flat[:usable].reshape(-1, n_signals).astype(np.int16)


def read_signal(folder: Path, record: str) -> tuple[Header, NDArray[np.int16]]:
    header = read_header(folder / f"{record}.hea")
    if set(header.formats) != {"212"}:
        raise IngestionError(f"{record}: only format 212 is supported, got {header.formats}")
    samples = decode_212((folder / f"{record}.dat").read_bytes(), header.n_signals)
    if len(samples) < header.n_samples:
        raise IngestionError(f"{record}: truncated signal")
    return header, samples[: header.n_samples]


@dataclass(frozen=True)
class Annotation:
    sample: int
    code: int
    aux: str


def decode_annotations(data: bytes) -> list[Annotation]:
    """MIT annotation format: 16-bit little-endian words, code in the top 6 bits and the time step
    in the low 10. SKIP carries a 32-bit step (high half first); AUX carries text for the
    annotation before it; NUM/SUB/CHN only set fields we do not need."""
    out: list[Annotation] = []
    t = 0
    i = 0
    n = len(data) - 1
    while i < n:
        word = data[i] | (data[i + 1] << 8)
        i += 2
        code, value = word >> 10, word & 0x3FF
        if code == 0 and value == 0:
            break
        if (code == SKIP and i + 4 > len(data)) or (code == AUX and i + value > len(data)):
            raise IngestionError("Truncated annotation")
        if code == SKIP:
            hi = data[i] | (data[i + 1] << 8)
            lo = data[i + 2] | (data[i + 3] << 8)
            step = (hi << 16) | lo
            if step >= 1 << 31:
                step -= 1 << 32
            t += step
            i += 4
        elif code == AUX:
            text = data[i : i + value].split(b"\0")[0].decode("latin-1")
            if out:
                last = out[-1]
                out[-1] = Annotation(last.sample, last.code, text)
            i += value + (value & 1)
        elif code in (NUM, SUB, CHN):
            continue
        else:
            t += value
            out.append(Annotation(t, code, ""))
    return out


def rhythm_label(aux: str) -> str | None:
    """Map MIT rhythms to challenge classes, excluding paced rhythms."""
    rhythm = aux.strip().rstrip("\0")
    if rhythm == "(N":
        return "N"
    if rhythm == "(AFIB":
        return "A"
    if rhythm == "(P":
        return None
    return "O"


@dataclass(frozen=True)
class Window:
    database: str
    record: str
    start: int
    label: str
    rhythm: str
    samples: NDArray[np.int16]
    fs: int


def rhythm_windows(
    database: str, folder: Path, record: str, seconds: int, channel: int = 0
) -> Iterator[Window]:
    """Back-to-back windows of ``seconds`` that lie wholly inside one annotated rhythm."""
    header, sig = read_signal(folder, record)
    notes = [
        a
        for a in decode_annotations((folder / f"{record}.atr").read_bytes())
        if a.code == RHYTHM_CODE and a.aux.startswith("(")
    ]
    length = seconds * header.fs
    for k, note in enumerate(notes):
        end = notes[k + 1].sample if k + 1 < len(notes) else len(sig)
        label = rhythm_label(note.aux)
        if label is None:
            continue
        for start in range(note.sample, end - length + 1, length):
            yield Window(
                database=database,
                record=record,
                start=start,
                label=label,
                rhythm=note.aux.strip(),
                samples=sig[start : start + length, channel],
                fs=header.fs,
            )
