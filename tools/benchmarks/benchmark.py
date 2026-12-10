"""Performance and resource benchmarks (T-10.2; NFR-PERF-01/02, NFR-RES-01).

Collects the durations and peak memory the pipeline already recorded (extract manifests,
training records) and measures API latency over 100 requests per endpoint with the ACTIVE
model, through the real app (validation + reliability + inference + explanation).

Run from the project root:  .venv/bin/python tools/benchmarks/benchmark.py
Writes reports/benchmarks/benchmarks.json and benchmarks.md. Only timings are written; the
demo profiles come from configs/app_config.yaml and no answers are stored.
"""

from __future__ import annotations

import json
import platform
import resource
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from heartguard.api.app import create_app
from heartguard.config import load_settings
from heartguard.models import registry

RUNS = 100
RSS_LIMIT_BYTES = 12 * 1024**3  # NFR-RES-01
MEDIAN_TARGET_S = 2.0  # NFR-PERF-02 provisional goal


def _peak_rss() -> int:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


def _recorded_stages(root: Path) -> list[dict[str, Any]]:
    stages: list[dict[str, Any]] = []
    for path in sorted((root / "data" / "interim").glob("*_extract.json")):
        m = json.loads(path.read_text("utf-8"))
        stages.append(
            {
                "stage": f"extract {m['source_id']}",
                "rows": m["row_count"],
                "seconds": m["elapsed_seconds"],
                "peak_rss_bytes": m["peak_rss_bytes"],
            }
        )
    comparison = root / "reports" / "experiments" / "model_comparison.json"
    if comparison.is_file():
        run_id = json.loads(comparison.read_text("utf-8"))["run_id"]
        for path in sorted((root / "reports" / "experiments" / run_id).glob("*.json")):
            record = json.loads(path.read_text("utf-8"))
            if "candidate" not in record or "peak_rss_bytes" not in record:
                continue
            stages.append(
                {
                    "stage": f"train {record['candidate']} (run {run_id})",
                    "rows": record.get("cv_metrics", {}).get("rows"),
                    "seconds": record["duration_seconds"],
                    "peak_rss_bytes": record["peak_rss_bytes"],
                }
            )
    return stages


def _timed(client: TestClient, path: str, bodies: list[dict[str, Any]]) -> dict[str, Any]:
    seconds: list[float] = []
    outcomes: Counter[str] = Counter()
    for i in range(RUNS):
        started = time.perf_counter()
        response = client.post(path, json=bodies[i % len(bodies)])
        seconds.append(time.perf_counter() - started)
        state = response.json().get("state", "") if response.status_code == 200 else ""
        outcomes[f"{response.status_code} {state}".strip()] += 1
    ordered = sorted(seconds)
    return {
        "endpoint": path,
        "runs": RUNS,
        "median_s": round(statistics.median(seconds), 4),
        "p95_s": round(ordered[int(0.95 * len(ordered)) - 1], 4),
        "max_s": round(ordered[-1], 4),
        "outcomes": dict(outcomes),
    }


def main() -> int:
    root = Path.cwd()
    settings = load_settings(root)
    version = registry.active_version(settings)
    profiles = [p.values for p in settings.app.demo_profiles]
    client = TestClient(create_app(settings))

    started = time.perf_counter()
    model = client.get("/api/health").json()["ml_model"]  # first model load
    first_load_s = round(time.perf_counter() - started, 3)

    base = next(p for p in profiles if p.get("smokeless_tobacco") is True)
    latency = [
        _timed(client, "/api/risk", profiles),
        _timed(client, "/api/assess", profiles),
        _timed(
            client,
            "/api/assess/scenario",
            [{"base": base, "mode": "intervention", "changes": {"smokeless_tobacco": False}}],
        ),
    ]
    stages = _recorded_stages(root)
    peak = max([_peak_rss(), *(s["peak_rss_bytes"] for s in stages)])
    result = {
        "machine": {
            "platform": platform.platform(),
            "processor": platform.processor() or platform.machine(),
            "python": platform.python_version(),
        },
        "model_version": version,
        "model_status": model,
        "first_model_load_s": first_load_s,
        "latency": latency,
        "recorded_stages": stages,
        "peak_rss_bytes": peak,
        "checks": {
            "NFR-PERF-02 median <= 2 s (every endpoint)": all(
                r["median_s"] <= MEDIAN_TARGET_S for r in latency
            ),
            "NFR-RES-01 peak RSS < 12 GB": peak < RSS_LIMIT_BYTES,
        },
    }
    out = root / "reports" / "benchmarks"
    out.mkdir(parents=True, exist_ok=True)
    (out / "benchmarks.json").write_text(json.dumps(result, indent=2) + "\n", "utf-8")
    (out / "benchmarks.md").write_text(_markdown(result), "utf-8")
    print(_markdown(result))
    return 0 if all(result["checks"].values()) else 1


def _markdown(r: dict[str, Any]) -> str:
    gb = 1024**3
    lines = [
        "# Benchmarks (T-10.2)",
        "",
        f"Machine: {r['machine']['platform']} · {r['machine']['processor']} · "
        f"Python {r['machine']['python']}",
        f"Model: {r['model_version']} · first load {r['first_model_load_s']} s",
        "",
        f"## API latency ({RUNS} requests each, demo profiles, model already loaded)",
        "",
        "| Endpoint | Median s | p95 s | Max s | Outcomes |",
        "|---|---|---|---|---|",
        *(
            f"| `{x['endpoint']}` | {x['median_s']} | {x['p95_s']} | {x['max_s']} | "
            f"{', '.join(f'{k}: {v}' for k, v in x['outcomes'].items())} |"
            for x in r["latency"]
        ),
        "",
        "`/api/assess` includes validation, reliability checks, inference and the SHAP "
        "explanation; answers outside the survey data are withheld before inference.",
        "",
        "## Pipeline stages (as recorded when they ran)",
        "",
        "| Stage | Rows | Seconds | Peak RSS GB |",
        "|---|---|---|---|",
        *(
            f"| {s['stage']} | {s['rows'] or '—'} | {s['seconds']} | "
            f"{s['peak_rss_bytes'] / gb:.2f} |"
            for s in r["recorded_stages"]
        ),
        "",
        f"Peak RSS overall: {r['peak_rss_bytes'] / gb:.2f} GB",
        "",
        "## Checks",
        "",
        *(f"- {'PASS' if ok else 'FAIL'} — {name}" for name, ok in r["checks"].items()),
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
