"""Simulator scenarios (T-18.3): deterministic, contract-valid, and consistent with the
danger-sign rules in configs/iot.yaml (docs/28 §6, §11)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from heartguard.cli import main
from heartguard.config import load_settings
from heartguard.config.iot_config import IotConfig, load_iot_config
from heartguard.errors import ConfigError
from heartguard.iot.contract import EventFrame, EventType, VitalsFlag, VitalsFrame
from heartguard.iot.simulator import SCENARIOS, Scenario, simulate

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG = load_iot_config(load_settings(REPO_ROOT, environ={}))


def _longest(frames: list[VitalsFrame], ok: Callable[[VitalsFrame], bool]) -> int:
    best = run = 0
    for f in frames:
        run = run + 1 if ok(f) else 0
        best = max(best, run)
    return best


def _signs(s: Scenario, c: IotConfig) -> set[str]:
    """Which danger signs the frames satisfy — a test-side check of the scenario labels,
    not the app's engine (that is T-18.6, in Kotlin)."""
    v, d, q = s.vitals(), c.danger_signs, c.signal_quality_min
    found = set()
    if _longest(v, lambda f: f.signal_quality >= q and 0 < f.spo2_pct <= d.low_spo2.max_pct) >= (
        d.low_spo2.window_seconds
    ):
        found.add("low_spo2")
    rest = d.high_hr_rest
    if (
        _longest(
            v,
            lambda f: (
                f.signal_quality >= q
                and f.hr_bpm >= rest.min_bpm
                and f.motion_g <= rest.max_motion_g
            ),
        )
        >= rest.window_seconds
    ):
        found.add("high_hr_rest")
    if _longest(v, lambda f: f.signal_quality >= q and 0 < f.hr_bpm <= d.low_hr.max_bpm) >= (
        d.low_hr.window_seconds
    ):
        found.add("low_hr")
    sensor_off = any(e.type is EventType.SENSOR_OFF for e in s.events())
    if not sensor_off and _longest(v, lambda f: f.contact and f.hr_bpm == 0) >= (
        d.no_pulse.window_seconds
    ):
        found.add("no_pulse")
    fall = d.fall
    for i, f in enumerate(v):
        if f.motion_g >= fall.impact_g:
            after = v[i + 1 :]
            still = _longest(after, lambda g: abs(g.motion_g - 1.0) <= fall.stillness_band_g)
            if (
                still >= fall.stillness_seconds
                and after
                and abs(after[0].motion_g - 1.0) <= (fall.stillness_band_g)
            ):
                found.add("fall")
    return found


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_scenario_frames_match_their_expected_result(name: str) -> None:
    scenario = simulate(name, CONFIG)
    signs = _signs(scenario, CONFIG)
    if scenario.expected_action == "danger_sign":
        assert signs == {scenario.expected_sign}
    else:
        assert signs == set(), signs


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_scenarios_are_deterministic_and_seeded(name: str) -> None:
    assert simulate(name, CONFIG, 1).to_jsonl() == simulate(name, CONFIG, 1).to_jsonl()
    if name != "flatline":  # flatline noise is tiny but still seeded
        assert simulate(name, CONFIG, 1).to_jsonl() != simulate(name, CONFIG, 2).to_jsonl()


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_every_emitted_line_decodes_and_readings_are_contiguous(name: str) -> None:
    scenario = simulate(name, CONFIG)
    for line in scenario.to_jsonl().splitlines():
        record = json.loads(line)
        cls = EventFrame if record["channel"] == "event" else VitalsFrame
        cls.decode(bytes.fromhex(record["hex"]))
    seqs = [f.seq for f in scenario.vitals()]
    assert seqs == list(range(len(seqs)))
    arrivals = [d.arrival_s for d in scenario.deliveries]
    assert arrivals == sorted(arrivals)


def test_finger_removed_sends_sensor_off_and_drops_contact() -> None:
    s = simulate("finger_removed", CONFIG)
    assert [e.type for e in s.events()] == [EventType.SENSOR_OFF]
    assert not s.vitals()[-1].contact


def test_low_battery_warns_at_both_levels() -> None:
    s = simulate("low_battery", CONFIG)
    levels = [e.value for e in s.events() if e.type is EventType.LOW_BATTERY]
    w = CONFIG.warnings
    assert levels == [w.battery_low_pct, w.battery_critical_pct]


def test_ble_dropout_replays_held_readings_once() -> None:
    s = simulate("ble_dropout", CONFIG)
    buffered = [d for d in s.deliveries if d.channel == "buffer"]
    assert buffered
    assert all(VitalsFlag.BUFFERED in d.frame.flags for d in buffered)  # type: ignore[union-attr]
    live = [d.arrival_s for d in s.deliveries if d.channel == "vitals"]
    gap = max(b - a for a, b in zip(live, live[1:], strict=False))
    assert gap > CONFIG.warnings.disconnect_seconds


def test_exercise_heart_rate_is_gated_by_motion() -> None:
    v = simulate("exercise", CONFIG).vitals()
    assert all(f.hr_bpm >= CONFIG.danger_signs.high_hr_rest.min_bpm - 20 for f in v)
    assert all(f.motion_g > CONFIG.danger_signs.high_hr_rest.max_motion_g for f in v)


def test_unknown_scenario_is_rejected() -> None:
    with pytest.raises(KeyError, match="unknown scenario"):
        simulate("nope", CONFIG)


def test_battery_levels_must_be_ordered() -> None:
    from heartguard.config.settings import load_yaml_config

    bad = (REPO_ROOT / "configs" / "iot.yaml").read_text("utf-8")
    bad = bad.replace("battery_critical_pct: 5", "battery_critical_pct: 20")
    path = REPO_ROOT / "tests" / "fixtures" / "iot" / "_bad_iot.yaml"
    path.write_text(bad, "utf-8")
    try:
        with pytest.raises(ConfigError):
            load_yaml_config(path, IotConfig)
    finally:
        path.unlink()


def test_cli_lists_and_writes_scenarios(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["iot", "scenarios"]) == 0
    assert "fall_still" in capsys.readouterr().out
    out = tmp_path / "flatline.jsonl"
    assert main(["iot", "simulate", "--scenario", "flatline", "--out", str(out)]) == 0
    assert len(out.read_text("utf-8").splitlines()) == len(simulate("flatline", CONFIG).deliveries)


def test_shared_fixture_is_current() -> None:
    """The Kotlin engine tests replay this file; regenerate with `heartguard iot fixtures`."""
    from heartguard.iot.simulator import fixture

    on_disk = json.loads((REPO_ROOT / "tests/fixtures/iot/scenarios.json").read_text("utf-8"))
    assert on_disk == fixture(CONFIG)
