"""Contract for ``configs/iot.yaml`` (P18, docs/28)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.config.settings import Settings, load_yaml_config

IOT_CONFIG_FILE = Path("configs") / "iot.yaml"


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Sampling(_StrictModel):
    vitals_hz: Literal[1]
    ecg_hz: int = Field(ge=100, le=1000)
    ecg_frame_samples: int = Field(ge=1, le=100)
    ecg_recording_seconds: int = Field(ge=10, le=120)
    buffer_minutes: int = Field(ge=1, le=120)


class LowSpo2(_StrictModel):
    max_pct: int = Field(ge=80, le=95)
    window_seconds: int = Field(ge=5, le=300)


class HighHrRest(_StrictModel):
    min_bpm: int = Field(ge=100, le=220)
    window_seconds: int = Field(ge=5, le=300)
    max_motion_g: float = Field(gt=1.0, le=3.0)


class LowHr(_StrictModel):
    max_bpm: int = Field(ge=20, le=60)
    window_seconds: int = Field(ge=5, le=300)


class NoPulse(_StrictModel):
    window_seconds: int = Field(ge=3, le=60)


class Fall(_StrictModel):
    impact_g: float = Field(ge=1.5, le=8.0)
    stillness_seconds: int = Field(ge=5, le=120)
    stillness_band_g: float = Field(gt=0, le=0.5)


class BpCrisis(_StrictModel):
    systolic_min: int = Field(ge=160, le=220)
    diastolic_min: int = Field(ge=100, le=140)


class BpLow(_StrictModel):
    systolic_max: int = Field(ge=70, le=100)


class DangerSigns(_StrictModel):
    low_spo2: LowSpo2
    high_hr_rest: HighHrRest
    low_hr: LowHr
    no_pulse: NoPulse
    fall: Fall
    bp_crisis: BpCrisis
    bp_low: BpLow


class Warnings(_StrictModel):
    battery_low_pct: int = Field(ge=5, le=50)
    battery_critical_pct: int = Field(ge=1, le=20)
    disconnect_seconds: int = Field(ge=5, le=300)

    @model_validator(mode="after")
    def _order(self) -> Warnings:
        if self.battery_critical_pct >= self.battery_low_pct:
            raise ValueError("battery_critical_pct must be below battery_low_pct")
        return self


class Retention(_StrictModel):
    phone_days: int = Field(ge=1, le=365)
    summaries_days: int = Field(ge=1, le=3650)
    alerts_days: int = Field(ge=1, le=3650)


class Trend(_StrictModel):
    """1-6-month trend warning (T-18.9): recent days against the user's own earlier days."""

    recent_days: int = Field(ge=7, le=60)
    baseline_days: int = Field(ge=28, le=365)
    min_recent_days: int = Field(ge=1, le=60)
    min_baseline_days: int = Field(ge=1, le=365)
    min_recent_bp: int = Field(ge=1, le=30)
    min_baseline_bp: int = Field(ge=1, le=30)
    hr_change_bpm: float = Field(gt=0, le=30)
    sbp_change_mmhg: float = Field(gt=0, le=40)
    spo2_change_pct: float = Field(gt=0, le=10)

    @model_validator(mode="after")
    def _windows(self) -> Trend:
        if self.baseline_days <= self.recent_days:
            raise ValueError("baseline_days must be longer than recent_days")
        if self.min_recent_days > self.recent_days:
            raise ValueError("min_recent_days cannot exceed recent_days")
        if self.min_baseline_days > self.baseline_days - self.recent_days:
            raise ValueError("min_baseline_days cannot exceed the baseline window")
        return self


class RiskMode(_StrictModel):
    min_days: int = Field(ge=1, le=30)
    min_wear_hours_per_day: int = Field(ge=1, le=24)
    device_window_days: int = Field(ge=1, le=30)
    rest_max_motion_g: float = Field(gt=1.0, le=2.0)
    min_bp_readings: int = Field(ge=1, le=30)
    bp_window_days: int = Field(ge=1, le=30)
    horizons_years: tuple[float, ...] = Field(min_length=1)
    trend: Trend

    @model_validator(mode="after")
    def _days(self) -> RiskMode:
        if self.min_days > self.device_window_days:
            raise ValueError("min_days cannot exceed device_window_days")
        return self


class IotConfig(_StrictModel):
    schema_version: Literal[1]
    sampling: Sampling
    signal_quality_min: int = Field(ge=0, le=100)
    danger_signs: DangerSigns
    warnings: Warnings
    countdown_seconds: int = Field(ge=15, le=60)
    repeat_suppression_minutes: int = Field(ge=1, le=120)
    retention: Retention
    risk_mode: RiskMode


def load_iot_config(settings: Settings) -> IotConfig:
    """Load and validate ``configs/iot.yaml``."""
    return load_yaml_config(settings.project_root / IOT_CONFIG_FILE, IotConfig)
