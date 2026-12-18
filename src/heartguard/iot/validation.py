"""T-18.10 validation report (docs/28 §12): measured numbers only, nothing estimated.

Inputs (CSV, in ``reports/iot/data/`` and any folder below it, one per phone):

- ``oximeter.csv`` (filled by hand): ``person,condition,kit_hr,ref_hr,kit_spo2,ref_spo2``;
  SpO2 columns may be blank. ``person`` is a code such as P01, never a name.
- ``falls.csv`` (filled by hand): ``trial,activity,is_fall,alarm,minutes``.
- ``test_days.txt`` (optional): dates (YYYY-MM-DD), one per line, when scripted tests were run;
  they are left out of the false-alarm rate.
- ``app_alarms.csv``, ``app_uploads.csv``, ``app_pushes.csv``, ``app_wear.csv``: exported by the
  app (debug build, Live -> Demo -> Export validation log).

Every section that lacks its file says so instead of showing a number.
"""

from __future__ import annotations

import csv
import math
import statistics
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from heartguard.errors import DataValidationError

SIGN_LABELS = {
    "fall": "Fall and no movement",
    "low_spo2": "Very low oxygen",
    "high_hr_rest": "Very high heart rate at rest",
    "low_hr": "Very low heart rate",
    "no_pulse": "No pulse detected",
}
GATE_M_LATENCY_MS = 3000  # docs/28 §6.4: alarm <= 3 s after the danger sign is confirmed
HR_GOAL_BPM = 5  # docs/28 §12.1: a goal to report against, not a promise
SPO2_GOAL_PCT = 4  # ISO 80601-2-61: Arms <= 4 % for SpO2 70-100 % (RMSE below is Arms)


# --- reading ----------------------------------------------------------------------


def _rows(data_dir: Path, name: str) -> list[dict[str, str]]:
    """All rows of every ``name`` under ``data_dir``, duplicates dropped, file order kept."""
    seen: set[tuple[tuple[str, str], ...]] = set()
    out: list[dict[str, str]] = []
    for path in sorted(data_dir.rglob(name)):
        with path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                clean = {k.strip(): (v or "").strip() for k, v in row.items() if k}
                key = tuple(sorted(clean.items()))
                if key not in seen:
                    seen.add(key)
                    out.append(clean)
    return out


def _num(row: dict[str, str], key: str, where: str) -> float | None:
    raw = row.get(key, "")
    if raw == "":
        return None
    try:
        return float(raw)
    except ValueError:
        raise DataValidationError(f"{where}: '{key}' is not a number: {raw!r}") from None


def _flag(row: dict[str, str], key: str, where: str) -> bool:
    raw = row.get(key, "").lower()
    if raw in {"1", "yes", "y", "true"}:
        return True
    if raw in {"0", "no", "n", "false"}:
        return False
    raise DataValidationError(f"{where}: '{key}' must be 1/0 or yes/no, got {raw!r}")


# --- statistics -------------------------------------------------------------------


def _percentile(values: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile (as numpy's default)."""
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * q / 100
    lo = math.floor(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


@dataclass(frozen=True)
class Agreement:
    """Kit minus reference: bias, spread, RMSE and Bland-Altman 95 % limits."""

    n: int
    people: int
    bias: float
    sd: float
    rmse: float
    mae: float
    loa_low: float
    loa_high: float
    within_goal_pct: float
    goal: float


def agreement(pairs: Sequence[tuple[str, float, float]], goal: float) -> Agreement | None:
    """``pairs`` = (person, kit, reference). None for fewer than two pairs."""
    if len(pairs) < 2:
        return None
    diffs = [kit - ref for _, kit, ref in pairs]
    bias = statistics.fmean(diffs)
    sd = statistics.stdev(diffs)
    return Agreement(
        n=len(diffs),
        people=len({p for p, _, _ in pairs}),
        bias=bias,
        sd=sd,
        rmse=math.sqrt(statistics.fmean(d * d for d in diffs)),
        mae=statistics.fmean(abs(d) for d in diffs),
        loa_low=bias - 1.96 * sd,
        loa_high=bias + 1.96 * sd,
        within_goal_pct=100 * sum(abs(d) <= goal for d in diffs) / len(diffs),
        goal=goal,
    )


@dataclass(frozen=True)
class Spread:
    n: int
    median: float
    p95: float
    max: float


def spread(values: Sequence[float]) -> Spread | None:
    if not values:
        return None
    return Spread(len(values), statistics.median(values), _percentile(values, 95), max(values))


# --- sections ---------------------------------------------------------------------


@dataclass
class Report:
    hr: dict[str, Agreement | None] = field(default_factory=dict)
    spo2: dict[str, Agreement | None] = field(default_factory=dict)
    falls: dict[str, Any] | None = None
    latency_kit: Spread | None = None
    latency_demo: Spread | None = None
    latency_missing: int = 0
    upload: Spread | None = None
    push: Spread | None = None
    end_to_end: Spread | None = None
    false_alarms: dict[str, Any] | None = None
    missing: list[str] = field(default_factory=list)
    source: str = "reports/iot/data/"
    fake: bool = False  # made by tools/iot/make_fake_validation.py: never a measurement


def _oximeter(rows: list[dict[str, str]], report: Report) -> None:
    if not rows:
        report.missing.append("oximeter.csv")
        return
    by_cond: dict[str, dict[str, list[tuple[str, float, float]]]] = {}
    for i, row in enumerate(rows, start=2):
        where = f"oximeter.csv row {i}"
        person = row.get("person", "")
        if not person:
            raise DataValidationError(f"{where}: person code missing")
        cond = row.get("condition", "") or "all"
        for vital in ("hr", "spo2"):
            kit, ref = _num(row, f"kit_{vital}", where), _num(row, f"ref_{vital}", where)
            if kit is None or ref is None:
                continue
            for c in (cond, "all") if cond != "all" else ("all",):
                by_cond.setdefault(vital, {}).setdefault(c, []).append((person, kit, ref))
    report.hr = {c: agreement(p, HR_GOAL_BPM) for c, p in by_cond.get("hr", {}).items()}
    report.spo2 = {c: agreement(p, SPO2_GOAL_PCT) for c, p in by_cond.get("spo2", {}).items()}


def _falls(rows: list[dict[str, str]], report: Report) -> None:
    if not rows:
        report.missing.append("falls.csv")
        return
    falls = alarmed = false_alarms = 0
    minutes = 0.0
    by_activity: Counter[str] = Counter()
    for i, row in enumerate(rows, start=2):
        where = f"falls.csv row {i}"
        is_fall, alarm = _flag(row, "is_fall", where), _flag(row, "alarm", where)
        if is_fall:
            falls += 1
            alarmed += alarm
        else:
            minutes += _num(row, "minutes", where) or 0.0
            if alarm:
                false_alarms += 1
                by_activity[row.get("activity", "?") or "?"] += 1
    report.falls = {
        "fall_trials": falls,
        "detected": alarmed,
        "sensitivity_pct": 100 * alarmed / falls if falls else None,
        "activity_minutes": minutes,
        "false_alarms": false_alarms,
        "false_alarms_per_hour": false_alarms / (minutes / 60) if minutes else None,
        "false_alarms_by_activity": dict(by_activity),
    }


def _day(ms: float) -> date:
    return datetime.fromtimestamp(ms / 1000, tz=UTC).astimezone().date()


def _app(data_dir: Path, report: Report, test_days: set[date]) -> None:
    alarms = _rows(data_dir, "app_alarms.csv")
    if not alarms:
        report.missing.append("app_alarms.csv")
    kit: list[float] = []
    demo: list[float] = []
    real_by_sign: Counter[str] = Counter()
    for i, row in enumerate(alarms, start=2):
        where = f"app_alarms.csv row {i}"
        at = _num(row, "at_ms", where)
        lat = _num(row, "latency_ms", where)
        is_demo = _flag(row, "demo", where)
        if lat is None:
            report.latency_missing += 1
        elif is_demo:
            demo.append(lat)
        else:
            kit.append(lat)
        if not is_demo and at is not None and _day(at) not in test_days:
            real_by_sign[row.get("sign", "?")] += 1
    report.latency_kit, report.latency_demo = spread(kit), spread(demo)

    wear_rows = _rows(data_dir, "app_wear.csv")
    if not wear_rows:
        report.missing.append("app_wear.csv")
    else:
        hours = 0.0
        for i, row in enumerate(wear_rows, start=2):
            day = date.fromisoformat(row["date"])
            if day not in test_days:
                hours += _num(row, "wear_hours", f"app_wear.csv row {i}") or 0.0
        total = sum(real_by_sign.values())
        report.false_alarms = {
            "wear_hours": hours,
            "alarms": total,
            "per_24h": total / hours * 24 if hours else None,
            "by_sign": dict(real_by_sign),
            "test_days_excluded": sorted(d.isoformat() for d in test_days),
        }

    uploads = {r["alert_id"]: r for r in _rows(data_dir, "app_uploads.csv") if r.get("alert_id")}
    pushes = {r["alert_id"]: r for r in _rows(data_dir, "app_pushes.csv") if r.get("alert_id")}
    if not uploads:
        report.missing.append("app_uploads.csv")
    if not pushes:
        report.missing.append("app_pushes.csv")
    up = {k: float(r["uploaded_ms"]) - float(r["decided_ms"]) for k, r in uploads.items()}
    push = {k: float(r["received_ms"]) - float(r["server_sent_ms"]) for k, r in pushes.items()}
    report.upload, report.push = spread(list(up.values())), spread(list(push.values()))
    report.end_to_end = spread([up[k] + push[k] for k in up.keys() & push.keys()])


def build_report(data_dir: Path) -> Report:
    report = Report()
    test_days: set[date] = set()
    for path in sorted(data_dir.rglob("test_days.txt")):
        for line in path.read_text("utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                test_days.add(date.fromisoformat(line.strip()))
    _oximeter(_rows(data_dir, "oximeter.csv"), report)
    _falls(_rows(data_dir, "falls.csv"), report)
    _app(data_dir, report, test_days)
    report.source = data_dir.as_posix().rstrip("/") + "/"
    oximeter = _rows(data_dir, "oximeter.csv")
    report.fake = any(data_dir.rglob("FAKE_DATA.txt")) or any(
        r.get("person", "").upper().startswith("FAKE") for r in oximeter
    )
    return report


# --- writing ----------------------------------------------------------------------


def _f(x: float | None, digits: int = 1) -> str:
    return "—" if x is None else f"{x:.{digits}f}"


def _agreement_table(title: str, unit: str, rows: dict[str, Agreement | None]) -> Iterable[str]:
    yield f"### {title}\n"
    shown = {c: a for c, a in rows.items() if a is not None}
    if not shown:
        yield "Not measured yet (fewer than two paired readings).\n"
        return
    goal = next(iter(shown.values())).goal
    yield (
        f"| Condition | Pairs | People | Bias ({unit}) | SD | RMSE | MAE | "
        f"95 % limits of agreement | Within ±{goal:g} {unit} |"
    )
    yield "|---|---|---|---|---|---|---|---|---|"
    for cond in sorted(shown, key=lambda c: (c == "all", c)):
        a = shown[cond]
        yield (
            f"| {cond} | {a.n} | {a.people} | {a.bias:+.1f} | {a.sd:.1f} | {a.rmse:.1f} | "
            f"{a.mae:.1f} | {a.loa_low:+.1f} to {a.loa_high:+.1f} | {a.within_goal_pct:.0f} % |"
        )
    yield ""


def _spread_row(name: str, s: Spread | None, gate: bool = False) -> str:
    if s is None:
        return f"| {name} | 0 | — | — | — | |"
    verdict = ""
    if gate:
        verdict = "meets ≤ 3 s" if s.p95 <= GATE_M_LATENCY_MS else "**over 3 s**"
    return f"| {name} | {s.n} | {s.median:.0f} | {s.p95:.0f} | {s.max:.0f} | {verdict} |"


def render(report: Report, generated: str) -> str:
    out: list[str] = ["# IoT validation (T-18.10)", ""]
    if report.fake:
        out += [
            "> **FAKE DATA.** Every number below is invented by "
            "`tools/iot/make_fake_validation.py` to test the pipeline. "
            "Not a measurement: never cite it.",
            "",
        ]
    out += [
        f"Generated {generated} by `heartguard iot validate` from `{report.source}` "
        "(docs/28 §12). Only measured numbers; a dash means not measured.",
        "",
        "## 1. Accuracy against a clinical pulse oximeter",
        "",
        "Kit minus reference. Bland–Altman 95 % limits = bias ± 1.96 SD.",
        "",
    ]
    out += _agreement_table("Heart rate", "bpm", report.hr)
    out += _agreement_table("Oxygen saturation (SpO₂)", "%", report.spo2)
    out += ["## 2. Fall detection (scripted trials)", ""]
    if report.falls is None:
        out += ["Not measured yet (`falls.csv` missing).", ""]
    else:
        f = report.falls
        by = ", ".join(f"{k} {v}" for k, v in sorted(f["false_alarms_by_activity"].items()))
        out += [
            f"- Falls detected: {f['detected']} of {f['fall_trials']} "
            f"(sensitivity {_f(f['sensitivity_pct'], 0)} %)",
            f"- False alarms during {f['activity_minutes']:.0f} min of daily activities: "
            f"{f['false_alarms']} ({_f(f['false_alarms_per_hour'], 2)} per hour)"
            + (f"; by activity: {by}" if by else ""),
            "",
        ]
    out += [
        "## 3. Alert timing",
        "",
        "| Step | Alerts | Median (ms) | 95th pct (ms) | Max (ms) | Gate M |",
        "|---|---|---|---|---|---|",
        _spread_row("Kit reading → alarm on the phone (kit)", report.latency_kit, gate=True),
        _spread_row("Same, replayed simulator scenarios (no Bluetooth)", report.latency_demo),
        _spread_row("Alarm decision → alert stored online", report.upload),
        _spread_row("Alert stored online → caregiver phone", report.push),
        _spread_row("Alarm decision → caregiver phone (joined by alert id)", report.end_to_end),
        "",
        "The kit-to-alarm time is the delay beyond the fastest Bluetooth delivery seen in the "
        "same session; the true value is this plus the minimum Bluetooth transit (tens of ms), "
        "which one clock cannot see. Online steps compare two phone clocks or a phone and the "
        "server, both set by network time; their error is not measured here. The 30-s countdown "
        "is by design and not included.",
        "",
    ]
    if report.latency_missing:
        out += [
            f"{report.latency_missing} alarm(s) had no kit timing "
            "(buffered readings or kit events).",
            "",
        ]
    out += ["## 4. False alarms during normal wear", ""]
    fa = report.false_alarms
    if fa is None:
        out += ["Not measured yet (`app_wear.csv` missing).", ""]
    else:
        by = ", ".join(f"{SIGN_LABELS.get(k, k)} {v}" for k, v in sorted(fa["by_sign"].items()))
        out += [
            f"- {fa['alarms']} alarm(s) in {fa['wear_hours']:.1f} h of wear: "
            f"{_f(fa['per_24h'], 2)} per 24 h" + (f" ({by})" if by else ""),
            "- Counted as false: the wearer was well on normal days. Scripted-test days left out: "
            + (", ".join(fa["test_days_excluded"]) or "none"),
            "",
        ]
    if report.missing:
        out += ["## Missing inputs", ""]
        out += [f"- `{name}`" for name in report.missing]
        out += [""]
    out += [
        "## Limits",
        "",
        "Small test group; one kit; an uncalibrated SpO₂ module; readings taken seated and after "
        "light exercise only. These numbers describe this prototype, not a medical device (D-61).",
        "",
    ]
    return "\n".join(out)


def to_json(report: Report) -> dict[str, Any]:
    def plain(x: Any) -> Any:
        if isinstance(x, Agreement | Spread):
            return x.__dict__
        if isinstance(x, dict):
            return {k: plain(v) for k, v in x.items()}
        return x

    return {k: plain(v) for k, v in report.__dict__.items()}
