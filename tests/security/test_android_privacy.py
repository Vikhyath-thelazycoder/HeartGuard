"""Privacy checks on the Android app's source (Gate M, T-18.11, docs/28 §10)."""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "android" / "app" / "src" / "main" / "java" / "dev" / "heartguard" / "app"

# Every store on the phone that holds health or contact data.
PHONE_STORES = [
    "prefs.clearAll()",
    "Online.clearLocal()",
    "AlertOutbox.clear()",
    "MonitorRepository.clear()",
    "BpStore.clear()",
    "DailySummaries.clear()",
    "ValidationLog.clear()",
]

VITAL_WORDS = re.compile(r"\b(hr|spo2|heartRate|systolic|diastolic|frame|lat|lon|phone)\b", re.I)


def delete_my_data_block() -> str:
    text = (SRC / "MainActivity.kt").read_text(encoding="utf-8")
    start = text.index("onDeleteData = {")
    return text[start : text.index('go("role")', start)]


def test_delete_my_data_deletes_online_first_then_every_phone_store() -> None:
    block = delete_my_data_block()
    online = block.index("Online.deleteMyData()")
    for store in PHONE_STORES:
        assert store in block, f"Delete my data does not call {store}"
        assert block.index(store) > online, f"{store} runs before the online delete"


def test_logs_never_carry_vital_values_or_location() -> None:
    for path in SRC.rglob("*.kt"):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for call in re.finditer(r"\bLog\.[vdiwe]\((.*)", line):
                # Only the values put into the message matter: $name or ${expression}.
                values = re.findall(r"\$\{([^}]*)\}|\$(\w+)", call.group(1))
                for value in ("".join(v) for v in values):
                    assert not VITAL_WORDS.search(value), f"{path.name}:{n} logs {line.strip()}"


def test_validation_export_stays_in_app_private_storage() -> None:
    text = (SRC / "ui" / "screens" / "LiveScreen.kt").read_text(encoding="utf-8")
    assert 'File(context.filesDir, "validation")' in text
    assert "getExternalFilesDir" not in text
