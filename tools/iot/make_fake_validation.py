"""Make FAKE T-18.10 input files to test the validation pipeline end to end.

Every number this writes is invented. Nothing from it may go into the thesis, the paper or
reports/iot/validation.md. The real files come from the protocol in reports/iot/README.md.

    .venv/bin/python tools/iot/make_fake_validation.py            # writes reports/iot/fake/
    .venv/bin/heartguard iot validate --data reports/iot/fake/data --out reports/iot/fake

Person codes start with FAKE so a fake row cannot pass for a real one.
"""

from __future__ import annotations

import argparse
import csv
import random
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

BANNER = "FAKE DATA: invented numbers for testing the pipeline. Not a measurement."


def _write(path: Path, header: list[str], rows: list[list[object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _ms(d: date, hour: float) -> int:
    start = datetime(d.year, d.month, d.day, tzinfo=UTC).astimezone()
    start = start.replace(hour=0, minute=0, second=0, microsecond=0)
    return int((start + timedelta(hours=hour)).timestamp() * 1000)


def make(out: Path, seed: int = 18, people: int = 15, first_day: date | None = None) -> Path:
    rng = random.Random(seed)  # noqa: S311 - seeded test data, not security
    out.mkdir(parents=True, exist_ok=True)
    (out / "FAKE_DATA.txt").write_text(BANNER + "\n", encoding="utf-8")
    first = first_day or date(2026, 12, 1)

    # 1. Accuracy: 3 readings per person seated and after exercise.
    oxi: list[list[object]] = []
    for p in range(1, people + 1):
        for cond, hr0, hr_sd, sp_sd in (("seated", 72, 2.5, 1.4), ("exercise", 104, 5.0, 2.0)):
            base = hr0 + rng.gauss(0, 8)
            for _ in range(3):
                ref_hr = round(base + rng.gauss(0, 2))
                ref_sp = min(100, round(97 + rng.gauss(0, 1)))
                kit_hr = round(ref_hr + rng.gauss(0.8, hr_sd))
                kit_sp = min(100, round(ref_sp + rng.gauss(-0.6, sp_sd)))
                oxi.append([f"FAKE{p:02d}", cond, kit_hr, ref_hr, kit_sp, ref_sp])
    _write(
        out / "oximeter.csv",
        ["person", "condition", "kit_hr", "ref_hr", "kit_spo2", "ref_spo2"],
        oxi,
    )

    # 2. Falls: 20 scripted falls, then everyday activities of 2 minutes each.
    falls: list[list[object]] = []
    trial = 0
    for _ in range(20):
        trial += 1
        falls.append([trial, "fall_mattress", 1, int(rng.random() < 0.9), ""])
    for activity in ("sit_fast", "lie_down", "bend", "jog", "stairs"):
        for _ in range(6):
            trial += 1
            p_false = 0.15 if activity == "sit_fast" else 0.02
            falls.append([trial, activity, 0, int(rng.random() < p_false), 2])
    _write(out / "falls.csv", ["trial", "activity", "is_fall", "alarm", "minutes"], falls)

    test_day = first
    (out / "test_days.txt").write_text(
        "# FAKE: day of the scripted trials\n" + test_day.isoformat() + "\n", encoding="utf-8"
    )

    # 3. Alarms: demo replays (no Bluetooth), kit alarms on the trial day, and a few
    # real false alarms during 14 days of normal wear.
    alarms: list[list[object]] = []
    for i in range(36):
        alarms.append([_ms(test_day, 10 + i / 60), "no_pulse", 1, round(rng.uniform(40, 400))])
    for i in range(20):
        alarms.append([_ms(test_day, 14 + i / 30), "fall", 0, round(rng.lognormvariate(6.2, 0.4))])
    wear: list[list[object]] = []
    for d in range(14):
        day = first + timedelta(days=d + 1)
        wear.append([day.isoformat(), round(rng.uniform(6, 12), 2)])
        if rng.random() < 0.15:
            sign = rng.choice(["high_hr_rest", "low_spo2", "fall"])
            alarms.append(
                [_ms(day, rng.uniform(8, 20)), sign, 0, round(rng.lognormvariate(6.0, 0.5))]
            )
    _write(out / "app_alarms.csv", ["at_ms", "sign", "demo", "latency_ms"], alarms)
    _write(out / "app_wear.csv", ["date", "wear_hours"], wear)

    # 4. Online timing for 12 alerts: phone upload, then push to the caregiver phone.
    uploads: list[list[object]] = []
    pushes: list[list[object]] = []
    for i in range(12):
        aid = str(uuid.UUID(int=rng.getrandbits(128)))
        decided = _ms(test_day, 16 + i / 20)
        uploaded = decided + round(rng.lognormvariate(6.5, 0.4))
        received = uploaded + round(rng.lognormvariate(7.0, 0.5))
        uploads.append([aid, decided, uploaded, "true"])
        pushes.append([aid, uploaded, received, "true"])
    _write(out / "app_uploads.csv", ["alert_id", "decided_ms", "uploaded_ms", "test"], uploads)
    _write(out / "app_pushes.csv", ["alert_id", "server_sent_ms", "received_ms", "test"], pushes)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=Path("reports/iot/fake/data"))
    ap.add_argument("--seed", type=int, default=18)
    ap.add_argument("--people", type=int, default=15)
    args = ap.parse_args()
    if args.out.resolve() == Path("reports/iot/data").resolve():
        raise SystemExit("refusing to write fake files into reports/iot/data (real measurements)")
    print(f"{BANNER}\nwrote {make(args.out, args.seed, args.people)}")


if __name__ == "__main__":
    main()
