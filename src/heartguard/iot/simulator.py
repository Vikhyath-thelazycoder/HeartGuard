"""Device simulator (docs/28 §11, T-18.3).

Each scenario is the exact sequence of Bluetooth frames the ESP32 kit would send, with the
second at which each frame reaches the phone. Runs are deterministic for a given seed, so the
app's emergency engine (T-18.6) can be tested against them before the hardware exists.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from heartguard.config.iot_config import IotConfig
from heartguard.iot.contract import EventFrame, EventType, VitalsFlag, VitalsFrame

Action = Literal["monitoring", "warning", "danger_sign"]
Channel = Literal["vitals", "event", "buffer"]


@dataclass(frozen=True)
class Delivery:
    arrival_s: float
    channel: Channel
    frame: VitalsFrame | EventFrame


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    expected_action: Action
    expected_sign: str | None
    deliveries: tuple[Delivery, ...]

    def vitals(self) -> list[VitalsFrame]:
        """Every vitals reading once, in device order (live and buffered)."""
        frames = {d.frame.seq: d.frame for d in self.deliveries if isinstance(d.frame, VitalsFrame)}
        return [frames[k] for k in sorted(frames)]

    def events(self) -> list[EventFrame]:
        return [d.frame for d in self.deliveries if isinstance(d.frame, EventFrame)]

    def to_jsonl(self) -> str:
        return "\n".join(
            json.dumps(
                {"arrival_s": d.arrival_s, "channel": d.channel, "hex": d.frame.encode().hex()}
            )
            for d in self.deliveries
        )


@dataclass
class _Run:
    rng: random.Random
    battery: float = 90.0
    t: int = 0
    seq: int = 0
    event_seq: int = 0
    deliveries: list[Delivery] = field(default_factory=list)
    held: list[VitalsFrame] = field(default_factory=list)  # generated while Bluetooth is down
    connected: bool = True

    def tick(
        self,
        hr: float,
        spo2: float,
        quality: int,
        motion_g: float,
        *,
        contact: bool = True,
        flags: VitalsFlag = VitalsFlag.NONE,
        battery_drain: float = 0.0,
    ) -> None:
        self.battery = max(0.0, self.battery - battery_drain)
        frame = VitalsFrame(
            seq=self.seq,
            device_time_ms=self.t * 1000,
            hr_bpm=max(0, min(250, round(hr))),
            spo2_pct=max(0, min(100, round(spo2))),
            signal_quality=quality,
            contact=contact,
            motion_g_x100=max(0, min(1600, round(motion_g * 100))),
            battery_pct=round(self.battery),
            flags=flags if self.connected else flags | VitalsFlag.BUFFERED,
        )
        if self.connected:
            self.deliveries.append(Delivery(float(self.t), "vitals", frame))
        else:
            self.held.append(frame)
        self.seq += 1
        self.t += 1

    def event(self, kind: EventType, value: int = 0) -> None:
        frame = EventFrame(seq=self.event_seq, device_time_ms=self.t * 1000, type=kind, value=value)
        self.deliveries.append(Delivery(float(self.t), "event", frame))
        self.event_seq += 1

    def reconnect(self) -> None:
        """Replay held readings over the buffer channel, as the firmware does."""
        self.connected = True
        self.deliveries.extend(Delivery(float(self.t), "buffer", f) for f in self.held)
        self.held = []

    def rest(self, seconds: int, hr: float = 68, spo2: float = 97.5) -> None:
        for _ in range(seconds):
            self.tick(
                hr + self.rng.gauss(0, 2),
                spo2 + self.rng.uniform(-0.5, 0.5),
                85 + self.rng.randint(-5, 5),
                1.0 + abs(self.rng.gauss(0, 0.015)),
            )


def _normal_rest(r: _Run, c: IotConfig) -> None:
    r.rest(120)


def _normal_walk(r: _Run, c: IotConfig) -> None:
    for _ in range(120):
        r.tick(95 + r.rng.gauss(0, 4), 97, 70, r.rng.uniform(1.2, 1.6))


def _exercise(r: _Run, c: IotConfig) -> None:
    gate = c.danger_signs.high_hr_rest.max_motion_g
    for _ in range(180):
        r.tick(150 + r.rng.gauss(0, 4), 96, 55, r.rng.uniform(gate + 0.3, gate + 0.9))


def _hr_rise_rest(r: _Run, c: IotConfig) -> None:
    rule = c.danger_signs.high_hr_rest
    r.rest(60)
    for i in range(20):
        r.rest(1, hr=68 + (rule.min_bpm + 9 - 68) * (i + 1) / 20)
    r.rest(rule.window_seconds + 60, hr=rule.min_bpm + 9)


def _spo2_fall(r: _Run, c: IotConfig) -> None:
    rule = c.danger_signs.low_spo2
    target = rule.max_pct - 3
    r.rest(60)
    for i in range(60):
        r.rest(1, spo2=97.5 - (97.5 - target) * (i + 1) / 60)
    r.rest(rule.window_seconds + 30, spo2=target)


def _flatline(r: _Run, c: IotConfig) -> None:
    r.rest(60)
    for _ in range(c.danger_signs.no_pulse.window_seconds + 20):
        r.tick(0, 0, 0, 1.0 + abs(r.rng.gauss(0, 0.005)))  # contact stays 1, no sensor-off event


def _finger_removed(r: _Run, c: IotConfig) -> None:
    r.rest(60)
    r.tick(70, 97, 30, 1.8)  # the pull
    r.event(EventType.SENSOR_OFF)
    for _ in range(60):
        r.tick(0, 0, 0, 1.0 + abs(r.rng.gauss(0, 0.05)), contact=False)


def _fall(r: _Run, c: IotConfig, *, recover: bool) -> None:
    rule = c.danger_signs.fall
    r.rest(60)
    r.tick(80, 97, 40, rule.impact_g + 0.7, flags=VitalsFlag.FALL_CANDIDATE)
    r.event(EventType.FALL_CANDIDATE, round((rule.impact_g + 0.7) * 100))
    if recover:
        r.rest(5, hr=85)
        for _ in range(60):
            r.tick(95 + r.rng.gauss(0, 3), 97, 70, r.rng.uniform(1.25, 1.6))
    else:
        band = rule.stillness_band_g / 3
        for _ in range(rule.stillness_seconds + 20):
            r.tick(78 + r.rng.gauss(0, 2), 97, 80, 1.0 + r.rng.uniform(-band, band))


def _motion_artifact(r: _Run, c: IotConfig) -> None:
    for _ in range(120):
        q = r.rng.randint(5, c.signal_quality_min - 10)
        r.tick(r.rng.uniform(40, 180), r.rng.uniform(85, 99), q, r.rng.uniform(1.5, 2.5))


def _low_battery(r: _Run, c: IotConfig) -> None:
    w = c.warnings
    r.battery = w.battery_low_pct + 2.4
    sent: set[int] = set()
    for _ in range(120):
        r.rest(1)
        r.battery = max(0.0, r.battery - 0.12)
        for level in (w.battery_low_pct, w.battery_critical_pct):
            if r.battery <= level and level not in sent:
                r.event(EventType.LOW_BATTERY, level)
                sent.add(level)


def _ble_dropout(r: _Run, c: IotConfig) -> None:
    r.rest(60)
    r.connected = False
    r.rest(c.warnings.disconnect_seconds + 90)
    r.reconnect()
    r.rest(30)


@dataclass(frozen=True)
class _Spec:
    description: str
    action: Action
    sign: str | None
    build: Callable[[_Run, IotConfig], None]


SCENARIOS: dict[str, _Spec] = {
    "normal_rest": _Spec("Seated, normal vitals", "monitoring", None, _normal_rest),
    "normal_walk": _Spec("Walking, HR about 95", "monitoring", None, _normal_walk),
    "exercise": _Spec("Exercise: HR 150 with high motion", "monitoring", None, _exercise),
    "hr_rise_rest": _Spec("Sudden HR rise at rest", "danger_sign", "high_hr_rest", _hr_rise_rest),
    "spo2_fall": _Spec("Gradual SpO2 fall below the limit", "danger_sign", "low_spo2", _spo2_fall),
    "flatline": _Spec(
        "Pulse stops while the sensor stays on", "danger_sign", "no_pulse", _flatline
    ),
    "finger_removed": _Spec(
        "Finger pulled out of the clip", "warning", "sensor_off", _finger_removed
    ),
    "fall_still": _Spec(
        "Fall then no movement", "danger_sign", "fall", lambda r, c: _fall(r, c, recover=False)
    ),
    "fall_recover": _Spec(
        "Fall then gets up and walks", "monitoring", None, lambda r, c: _fall(r, c, recover=True)
    ),
    "motion_artifact": _Spec(
        "Noisy readings, low signal quality", "monitoring", None, _motion_artifact
    ),
    "low_battery": _Spec("Battery runs down to critical", "warning", "low_battery", _low_battery),
    "ble_dropout": _Spec(
        "Bluetooth lost for 2 minutes, then reconnects", "warning", "disconnected", _ble_dropout
    ),
}


def simulate(name: str, config: IotConfig, seed: int = 0) -> Scenario:
    """Build one scenario deterministically."""
    if name not in SCENARIOS:
        raise KeyError(f"unknown scenario {name!r}; known: {', '.join(SCENARIOS)}")
    spec = SCENARIOS[name]
    run = _Run(random.Random(f"{name}:{seed}"))  # noqa: S311 - test data, not security
    spec.build(run, config)
    return Scenario(name, spec.description, spec.action, spec.sign, tuple(run.deliveries))


FIXTURE_SEEDS = (0, 1, 2)


def fixture(config: IotConfig, seeds: tuple[int, ...] = FIXTURE_SEEDS) -> dict[str, object]:
    """Every scenario at every seed, for the Kotlin engine tests (T-18.6).

    Each delivery is "arrival_s channel hex" so the file stays small and diff-friendly.
    """
    runs = []
    for name in SCENARIOS:
        for seed in seeds:
            sc = simulate(name, config, seed)
            runs.append(
                {
                    "name": name,
                    "seed": seed,
                    "expected_action": sc.expected_action,
                    "expected_sign": sc.expected_sign,
                    "deliveries": [
                        f"{d.arrival_s:g} {d.channel} {d.frame.encode().hex()}"
                        for d in sc.deliveries
                    ],
                }
            )
    return {"generated_by": "heartguard iot fixtures", "runs": runs}
