"""Build a self-contained timed playback of the two bundled ECG fixtures."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
data = json.loads((ROOT / "android/app/src/main/assets/ecg_demo.json").read_text())
if len(data) != 2 or any(len(x["samples"]) != 7500 for x in data):
    raise ValueError("ECG preview requires two 7,500-sample demo recordings")
output = ROOT / "reports/ecg/preview.html"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(
    Path(__file__)
    .with_name("preview.html")
    .read_text()
    .replace("/*RECORDS*/[]", json.dumps(data, separators=(",", ":")).replace("<", r"\u003c"))
)
