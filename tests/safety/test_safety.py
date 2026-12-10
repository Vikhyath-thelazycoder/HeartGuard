"""Medical-safety tests (docs/15, Gate I: AC-SF-01, AC-HG-01..05)."""

from __future__ import annotations

import warnings
from datetime import date
from pathlib import Path

import pytest
import yaml

from heartguard.config import load_settings
from heartguard.guidance.references import GuidanceConfig, load_guidance, stale_references
from heartguard.guidance.safety import (
    SafetyConfig,
    checkup_message,
    emergency_message,
    load_safety_config,
    scan_files,
    scan_text,
)
from heartguard.services.risk_service import NOTE_TEXT

pytestmark = pytest.mark.safety

REPO = Path(__file__).resolve().parents[2]
FRONTEND = REPO / "frontend"


@pytest.fixture(scope="module")
def safety() -> SafetyConfig:
    return load_safety_config(load_settings(REPO, environ={}))


@pytest.fixture(scope="module")
def guidance() -> GuidanceConfig:
    return load_guidance(load_settings(REPO, environ={}))


def user_visible_files() -> list[Path]:
    """Every file whose text reaches users: pages, UI scripts, content and copy configs."""
    files = [FRONTEND / "index.html", FRONTEND / "model.html"]
    files += sorted((FRONTEND / "src").rglob("*.js")) + sorted((FRONTEND / "src").rglob("*.json"))
    files += [REPO / "configs" / "guidance_references.yaml", REPO / "configs" / "app_config.yaml"]
    return files


def test_user_visible_files_exist() -> None:
    files = user_visible_files()
    assert len(files) >= 15
    assert all(path.is_file() for path in files)


def test_no_banned_wording_in_user_visible_files(safety: SafetyConfig) -> None:
    findings = scan_files(user_visible_files(), safety)
    assert findings == [], "\n".join(f"{f.location}: {f.excerpt}" for f in findings)


def test_no_banned_wording_in_safety_copy_and_api_messages(safety: SafetyConfig) -> None:
    texts = [
        safety.emergency.message,
        *safety.disclaimers.model_dump(exclude={"what_if"}).values(),
        *safety.disclaimers.what_if,
        safety.checkup_nudge.higher,
        safety.checkup_nudge.lower,
        *NOTE_TEXT.values(),
    ]
    for text in texts:
        assert scan_text(text, safety) == [], text


@pytest.mark.parametrize(
    "bad",
    [
        "This tool is 100% safe",
        "We guarantee results",
        "You will have a heart attack",
        "You do not have heart disease",
        "Quitting means you live longer by 5 years",
        "Take 75 mg aspirin daily",
        "Stop taking your tablets",
        "Your confidence score is 90",
        "You are healthy",
        "Smoking caused your result",
        "clinically validated tool",
    ],
)
def test_scanner_catches_banned_wording(safety: SafetyConfig, bad: str) -> None:
    assert scan_text(bad, safety)


@pytest.mark.parametrize(
    "fine",
    [
        "Cholesterol 248 mg/dL",
        "These are model estimates, not a guarantee of what will happen.",
        "This is an estimate, not a diagnosis.",
        "heart age 7 years younger",
    ],
)
def test_scanner_allows_safe_wording(safety: SafetyConfig, fine: str) -> None:
    assert scan_text(fine, safety) == []


def test_emergency_message_uses_configured_number(safety: SafetyConfig) -> None:
    settings = load_settings(REPO, environ={})
    assert settings.app.locale.emergency_number == "112"
    text = emergency_message(safety, settings.app.locale.emergency_number)
    assert "Call 112 now" in text and "{number}" not in text


def test_static_page_emergency_text_matches_config(safety: SafetyConfig) -> None:
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    expected = " ".join(emergency_message(safety, "112").split())
    plain = " ".join(html.replace("<strong>", "").replace("</strong>", "").split())
    assert plain.count(expected) == 2  # check section and guidance section (AC-HG-03)


def test_checkup_nudge_strength_only(safety: SafetyConfig) -> None:
    assert checkup_message(safety, 25)[0] == "higher"
    assert checkup_message(safety, 10)[0] == "higher"
    assert checkup_message(safety, 9)[0] == "lower"
    assert checkup_message(safety, None)[0] == "lower"
    assert "does not mean" in checkup_message(safety, 3)[1]


def test_five_what_if_disclaimers(safety: SafetyConfig) -> None:
    assert len(safety.disclaimers.what_if) == 5
    assert any("doctor" in d for d in safety.disclaimers.what_if)


# --- references (AC-HG-01, AC-HG-02, AC-HG-05) ---------------------------------------


def test_every_reference_has_required_fields_and_was_checked(guidance: GuidanceConfig) -> None:
    for ref in guidance.references:
        assert ref.url.startswith("https://")
        assert ref.last_checked_date <= date.today()
        assert ref.organisation and ref.title and ref.intended_use and ref.limitations


def test_every_topic_cites_a_reference(guidance: GuidanceConfig) -> None:
    for topic in guidance.topics:
        assert topic.references
        for ref_id in topic.references:
            assert guidance.reference(ref_id)


def test_emergency_symptoms_reference_exists(
    guidance: GuidanceConfig, safety: SafetyConfig
) -> None:
    assert (
        guidance.reference(safety.emergency.source_ref).organisation == "World Health Organization"
    )


def test_staleness_warning_after_twelve_months(guidance: GuidanceConfig) -> None:
    assert stale_references(guidance, date(2026, 10, 12)) == []
    assert len(stale_references(guidance, date(2027, 10, 13))) == len(guidance.references)


def test_references_are_current(guidance: GuidanceConfig) -> None:
    stale = stale_references(guidance, date.today())
    if stale:
        warnings.warn(
            f"Re-check stale guidance references: {[r.ref_id for r in stale]}", stacklevel=1
        )


def test_unknown_reference_in_topic_is_rejected() -> None:
    data = yaml.safe_load((REPO / "configs" / "guidance_references.yaml").read_text())
    data["topics"][0]["references"] = ["does_not_exist"]
    with pytest.raises(ValueError, match="unknown references"):
        GuidanceConfig.model_validate(data)
