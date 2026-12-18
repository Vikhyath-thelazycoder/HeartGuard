"""Safety wording in the Android app (Gate M, T-18.11, docs/28)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from heartguard.config import load_settings
from heartguard.guidance.safety import SafetyConfig, load_safety_config, scan_files

pytestmark = pytest.mark.safety

REPO = Path(__file__).resolve().parents[2]
APP = REPO / "android" / "app" / "src" / "main"

# Code that writes live alarms, alerts, pushes and notifications. Live monitoring says
# "vital sign out of range"; it never talks about heart attacks (docs/28 §1).
LIVE_ALERT_FILES = [
    APP / "java/dev/heartguard/app/engine/Emergency.kt",
    APP / "java/dev/heartguard/app/online/AlertOutbox.kt",
    APP / "java/dev/heartguard/app/online/PushService.kt",
    APP / "java/dev/heartguard/app/service/MonitorService.kt",
]


@pytest.fixture(scope="module")
def safety() -> SafetyConfig:
    return load_safety_config(load_settings(REPO, environ={}))


def app_text_files() -> list[Path]:
    return sorted(APP.rglob("*.kt")) + sorted((APP / "res").rglob("*.xml"))


def test_no_banned_wording_in_android_app(safety: SafetyConfig) -> None:
    files = app_text_files()
    assert len(files) >= 20
    findings = scan_files(files, safety)
    assert findings == [], "\n".join(f"{f.location}: {f.excerpt}" for f in findings)


@pytest.mark.parametrize("path", LIVE_ALERT_FILES, ids=lambda p: p.name)
def test_live_alerts_never_mention_heart_attack(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"heart[\s-]?attack|cardiac arrest|\bpredict", text, re.IGNORECASE)


def test_onboarding_states_the_limits() -> None:
    text = (APP / "java/dev/heartguard/app/ui/screens/OnboardingScreen.kt").read_text("utf-8")
    assert "cannot predict or diagnose a heart attack" in text
