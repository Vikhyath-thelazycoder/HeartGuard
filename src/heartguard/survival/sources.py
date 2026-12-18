"""NHANES and NHANES III files, linked mortality files and their exact layouts (T-19.2).

Every file name, column name and fixed-width position here was checked against the CDC files
on 2026-12-18 (NHANES column lists read from each XPT header; LMF layout from the CDC R read-in
program ``R_ReadInProgramAllSurveys.R``; NHANES III layouts from ``adult.sas``, ``exam.sas`` and
``lab.sas``). Nothing is downloaded at import time.
"""

from __future__ import annotations

import hashlib
import json
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from heartguard.config.survival_config import SurvivalConfig
from heartguard.errors import IngestionError

CYCLES: dict[int, str] = {
    1999: "",
    2001: "_B",
    2003: "_C",
    2005: "_D",
    2007: "_E",
    2009: "_F",
    2011: "_G",
    2013: "_H",
    2015: "_I",
    2017: "_J",
}
NHANES3 = 1988  # cycle label for NHANES III (1988-1994)
MG_DL_PER_MMOL = 38.67  # cholesterol


@dataclass(frozen=True)
class CycleFiles:
    year: int
    demo: str
    bpx: str
    bmx: str
    diq: str
    smq: str
    mcq: str
    tc: str  # file holding LBXTC
    hdl: str  # file holding the HDL column
    hdl_column: str

    @property
    def xpt(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(
                (self.demo, self.bpx, self.bmx, self.diq, self.smq, self.mcq, self.tc, self.hdl)
            )
        )

    @property
    def lmf(self) -> str:
        return f"NHANES_{self.year}_{self.year + 1}_MORT_2019_PUBLIC.dat"


def cycle_files(year: int) -> CycleFiles:
    s = CYCLES[year]
    if year <= 2003:
        lab = {1999: "LAB13", 2001: "L13_B", 2003: "L13_C"}[year]
        tc, hdl, hdl_col = lab, lab, "LBXHDD" if year == 2003 else "LBDHDL"
    else:
        tc, hdl, hdl_col = f"TCHOL{s}", f"HDL{s}", "LBDHDD"
    return CycleFiles(
        year, f"DEMO{s}", f"BPX{s}", f"BMX{s}", f"DIQ{s}", f"SMQ{s}", f"MCQ{s}", tc, hdl, hdl_col
    )


# --- linked mortality files (public use, follow-up to 2019-12-31) ------------------------------

# NHANES layout (1-based inclusive columns) from the CDC R program.
LMF_COLUMNS = {
    "seqn": (1, 6),
    "eligstat": (15, 15),
    "mortstat": (16, 16),
    "ucod_leading": (17, 19),
    "diabetes_mcod": (20, 20),
    "hyperten_mcod": (21, 21),
    "permth_int": (43, 45),
    "permth_exm": (46, 48),
}
LMF_NHANES3 = "NHANES_III_MORT_2019_PUBLIC.dat"


def _field(line: str, start: int, end: int) -> str:
    return line[start - 1 : end].strip()


def parse_lmf(lines: list[str]) -> pd.DataFrame:
    """Parse linked mortality records. Blank or ``.`` = missing; ``ucod_leading`` stays a
    3-character code (``""`` when a death has no released cause)."""
    rows = []
    for raw in lines:
        line = raw.rstrip("\r\n")
        if not line.strip():
            continue
        line = line.ljust(48)
        rec = {k: _field(line, a, b) for k, (a, b) in LMF_COLUMNS.items()}
        rows.append(rec)
    df = pd.DataFrame(rows, columns=list(LMF_COLUMNS))
    out = pd.DataFrame({"seqn": pd.to_numeric(df.seqn, errors="raise").astype(np.int64)})
    for col in ("eligstat", "mortstat", "permth_int", "permth_exm"):
        out[col] = pd.to_numeric(df[col].replace({".": "", "": None}), errors="coerce")
    out["ucod_leading"] = df.ucod_leading.replace({".": ""}).fillna("")
    if out.seqn.duplicated().any():
        raise IngestionError("linked mortality file has duplicate SEQN")
    bad = ~out.eligstat.isin([1, 2, 3])
    if bad.any():
        raise IngestionError(f"unexpected ELIGSTAT in {int(bad.sum())} records")
    return out


def read_lmf(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise IngestionError(f"missing linked mortality file {path}")
    return parse_lmf(path.read_text("latin-1").splitlines())


# --- NHANES III fixed-width files -----------------------------------------------------------

NHANES3_FILES = ("adult.dat", "exam.dat", "lab.dat")
NHANES3_LAYOUT: dict[str, dict[str, tuple[int, int]]] = {
    "adult.dat": {
        "seqn": (1, 5),
        "hssex": (15, 15),
        "hsageir": (18, 19),
        "sdppsu6": (43, 43),
        "sdpstra6": (44, 45),
        "had1": (1561, 1561),  # ever told sugar/diabetes
        "hac1c": (1467, 1467),  # congestive heart failure
        "hac1d": (1468, 1468),  # stroke
        "haf10": (1648, 1648),  # heart attack
        "har1": (2281, 2281),  # smoked 100+ cigarettes
        "har3": (2285, 2285),  # smoke cigarettes now
    },
    "exam.dat": {
        "seqn": (1, 5),
        "wtpfex6": (59, 67),
        "pep6dr": (1386, 1388),  # pulse rate (beats/min)
        "pepmnk1r": (1423, 1425),  # overall average systolic BP
        "bmpbmi": (1524, 1527),
        "mapf12r": (5151, 5151),  # pregnancy status recode
    },
    "lab.dat": {
        "seqn": (1, 5),
        "tcp": (1598, 1600),  # serum cholesterol mg/dL
        "hdp": (1622, 1624),  # HDL cholesterol mg/dL
    },
}


def parse_fixed(lines: list[str], layout: dict[str, tuple[int, int]]) -> pd.DataFrame:
    """Numeric columns from fixed-width lines; blank -> NaN."""
    data = {
        k: pd.to_numeric(
            pd.Series([ln[a - 1 : b].strip() for ln in lines]).replace("", None),
            errors="coerce",
        )
        for k, (a, b) in layout.items()
    }
    out = pd.DataFrame(data)
    out["seqn"] = out.seqn.astype(np.int64)
    return out


def read_nhanes3(folder: Path) -> dict[str, pd.DataFrame]:
    out = {}
    for name, layout in NHANES3_LAYOUT.items():
        path = folder / name
        if not path.is_file():
            raise IngestionError(f"missing NHANES III file {path}")
        lines = [ln for ln in path.read_text("latin-1").splitlines() if ln.strip()]
        out[name] = parse_fixed(lines, layout)
    return out


# --- downloads (public files; run by the owner, kept under data/, never committed) ------------


def raw_dir(data_dir: Path) -> Path:
    return data_dir / "raw" / "survival"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def planned_downloads(config: SurvivalConfig) -> list[tuple[str, str]]:
    """(relative path under data/raw/survival, URL) for every file P19 needs."""
    d = config.download
    out: list[tuple[str, str]] = []
    for year in CYCLES:
        files = cycle_files(year)
        out += [
            (f"nhanes/{year}/{f}.xpt", d.nhanes_url.format(year=year, file=f)) for f in files.xpt
        ]
        out.append((f"lmf/{files.lmf}", d.lmf_url.format(file=files.lmf)))
    out.append((f"lmf/{LMF_NHANES3}", d.lmf_url.format(file=LMF_NHANES3)))
    out += [(f"nhanes3/{f}", d.nhanes3_url.format(file=f)) for f in NHANES3_FILES]
    return out


def _tls() -> ssl.SSLContext:
    """Verified TLS; uses certifi's CA bundle when installed (some Python builds ship none)."""
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def download(config: SurvivalConfig, data_dir: Path, *, timeout: float = 120.0) -> dict[str, str]:
    """Fetch every missing file; write a SHA-256 manifest. Existing files are kept."""
    root = raw_dir(data_dir)
    context = _tls()
    manifest: dict[str, str] = {}
    for rel, url in planned_downloads(config):
        target = root / rel
        if not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_suffix(target.suffix + ".part")
            request = urllib.request.Request(url, headers={"User-Agent": "heartguard-p19"})  # noqa: S310
            try:
                with urllib.request.urlopen(  # noqa: S310
                    request, timeout=timeout, context=context
                ) as response:
                    if "html" in response.headers.get("Content-Type", ""):
                        raise IngestionError(f"{url} returned a web page, not a data file")
                    part.write_bytes(response.read())
            except (urllib.error.URLError, TimeoutError) as exc:
                raise IngestionError(f"download failed for {url}: {exc}") from None
            part.rename(target)
        manifest[rel] = _sha256(target)
    (root / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", "utf-8")
    return manifest
