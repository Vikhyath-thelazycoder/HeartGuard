"""T-18.10 validation report: statistics, missing inputs, CSV merging (docs/28 §12)."""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path
from types import ModuleType

import pytest

from heartguard.cli import main
from heartguard.errors import DataValidationError
from heartguard.iot.validation import agreement, build_report, render, spread


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def _ms(day: str, hour: int = 12) -> int:
    return int(datetime.fromisoformat(f"{day}T{hour:02d}:00:00").astimezone().timestamp() * 1000)


def test_agreement_matches_hand_calculation() -> None:
    a = agreement([("P01", 72, 70), ("P02", 80, 81), ("P01", 65, 62)], goal=2)
    assert a is not None
    diffs = [2, -1, 3]
    assert a.n == 3 and a.people == 2
    assert a.bias == pytest.approx(4 / 3)
    sd = math.sqrt(sum((d - 4 / 3) ** 2 for d in diffs) / 2)
    assert a.sd == pytest.approx(sd)
    assert a.rmse == pytest.approx(math.sqrt(14 / 3))
    assert a.loa_low == pytest.approx(4 / 3 - 1.96 * sd)
    assert a.within_goal_pct == pytest.approx(200 / 3)
    assert agreement([("P01", 1, 1)], goal=1) is None


def test_spread_percentile_is_linear() -> None:
    s = spread(list(range(1, 101)))
    assert s is not None
    assert s.median == 50.5 and s.p95 == pytest.approx(95.05) and s.max == 100
    assert spread([]) is None


def test_empty_folder_reports_every_input_as_missing(tmp_path: Path) -> None:
    report = build_report(tmp_path)
    assert set(report.missing) == {
        "oximeter.csv",
        "falls.csv",
        "app_alarms.csv",
        "app_wear.csv",
        "app_uploads.csv",
        "app_pushes.csv",
    }
    text = render(report, "now")
    assert "Not measured yet" in text
    assert "%" not in text.split("## 3.")[0].replace("95 %", "")  # no invented numbers


def test_full_report(tmp_path: Path) -> None:
    _write(
        tmp_path / "oximeter.csv",
        """
person,condition,kit_hr,ref_hr,kit_spo2,ref_spo2
P01,seated,72,70,97,98
P02,seated,66,67,,
P01,exercise,101,96,96,97
P02,exercise,110,108,95,97
""",
    )
    _write(
        tmp_path / "falls.csv",
        """
trial,activity,is_fall,alarm,minutes
1,fall forward,1,1,
2,fall side,1,0,
3,sit down fast,0,1,10
4,walk,0,0,50
""",
    )
    _write(tmp_path / "test_days.txt", "# scripted falls\n2026-12-20")
    _write(
        tmp_path / "patient/app_alarms.csv",
        f"""
at_ms,sign,demo,latency_ms
{_ms("2026-12-20")},fall,0,120
{_ms("2026-12-21")},high_hr_rest,0,80
{_ms("2026-12-21")},no_pulse,1,5
{_ms("2026-12-22")},fall,0,
""",
    )
    _write(
        tmp_path / "patient/app_wear.csv",
        "date,wear_hours\n2026-12-20,3.0\n2026-12-21,10.0\n2026-12-22,14.0",
    )
    _write(
        tmp_path / "patient/app_uploads.csv", "alert_id,decided_ms,uploaded_ms,test\na1,1000,1500,0"
    )
    _write(tmp_path / "patient/app_pushes.csv", "alert_id,server_sent_ms,received_ms,test")
    _write(
        tmp_path / "caregiver/app_pushes.csv",
        "alert_id,server_sent_ms,received_ms,test\na1,1490,2690,0\na2,5000,5800,1",
    )
    r = build_report(tmp_path)
    assert r.missing == []
    assert r.hr["all"] is not None and r.hr["all"].n == 4 and r.hr["all"].people == 2
    assert r.hr["seated"] is not None and r.hr["seated"].bias == pytest.approx(0.5)
    assert r.spo2["all"] is not None and r.spo2["all"].n == 3
    assert r.falls is not None
    assert r.falls["sensitivity_pct"] == 50
    assert r.falls["false_alarms_per_hour"] == pytest.approx(1.0)
    assert r.latency_kit is not None and r.latency_kit.n == 2  # demo and untimed kept apart
    assert r.latency_demo is not None and r.latency_demo.n == 1
    assert r.latency_missing == 1
    fa = r.false_alarms
    assert fa is not None
    assert fa["wear_hours"] == 24.0 and fa["alarms"] == 2  # test day and demo left out
    assert fa["per_24h"] == pytest.approx(2.0)
    assert r.end_to_end is not None and r.end_to_end.n == 1 and r.end_to_end.median == 1700
    assert r.push is not None and r.push.n == 2
    text = render(r, "now")
    assert "meets ≤ 3 s" in text
    assert "1 of 2" in text


def test_bad_values_are_refused(tmp_path: Path) -> None:
    _write(tmp_path / "falls.csv", "trial,activity,is_fall,alarm,minutes\n1,fall,maybe,1,")
    with pytest.raises(DataValidationError, match="is_fall"):
        build_report(tmp_path)
    _write(tmp_path / "falls.csv", "trial,activity,is_fall,alarm,minutes\n1,fall,1,1,")
    _write(tmp_path / "oximeter.csv", "person,condition,kit_hr,ref_hr\n,seated,70,70")
    with pytest.raises(DataValidationError, match="person"):
        build_report(tmp_path)


def test_cli_writes_the_report(tmp_path: Path) -> None:
    data, out = tmp_path / "data", tmp_path / "out"
    _write(
        data / "oximeter.csv", "person,condition,kit_hr,ref_hr\nP01,seated,70,71\nP02,seated,80,78"
    )
    assert main(["iot", "validate", "--data", str(data), "--out", str(out)]) == 0
    assert "| seated | 2 | 2 |" in (out / "validation.md").read_text("utf-8")
    assert (out / "validation.json").is_file()
    assert main(["iot", "validate", "--data", str(tmp_path / "nope"), "--out", str(out)]) == 1


def _fake_tool() -> ModuleType:
    import importlib.util

    path = Path(__file__).resolve().parents[2] / "tools" / "iot" / "make_fake_validation.py"
    spec = importlib.util.spec_from_file_location("make_fake_validation", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_fake_data_runs_every_section_and_is_marked_fake(tmp_path: Path) -> None:
    data = _fake_tool().make(tmp_path / "data")
    r = build_report(data)
    assert r.fake and r.missing == [] and r.latency_missing == 0
    text = render(r, "now")
    assert text.count("FAKE DATA") == 1
    assert "not measured yet" not in text.lower()
    assert f"from `{data.as_posix()}/`" in text


def test_real_data_is_not_marked_fake(tmp_path: Path) -> None:
    _write(tmp_path / "oximeter.csv", "person,condition,kit_hr,ref_hr\nP01,seated,70,71")
    assert not build_report(tmp_path).fake
    assert "FAKE" not in render(build_report(tmp_path), "now")


def test_fake_data_cannot_become_the_real_report(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    data = _fake_tool().make(tmp_path / "data")
    monkeypatch.chdir(tmp_path)
    assert main(["iot", "validate", "--data", str(data), "--out", "reports/iot"]) == 1
    assert not (tmp_path / "reports" / "iot" / "validation.md").exists()
