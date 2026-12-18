"""Markdown for the cohort model evaluation and model card (T-15.5). Numbers come from
``reports/cohort/evaluation.json`` and the model manifest; nothing is typed in by hand."""

# ruff: noqa: E501 — prose template lines are kept whole for readability

from __future__ import annotations

from typing import Any

from heartguard.config.settings import Settings

NAMES = {
    "dummy": "Dummy (same risk for everyone)",
    "cox": "Cox proportional hazards (cause-specific)",
    "discrete_logistic": "Discrete-time logistic regression",
    "discrete_xgboost": "Discrete-time XGBoost",
}


def _metric_labels(window: int) -> dict[str, str]:
    """Labels for the reported measures; ``auc_10y`` is the AUC at the end of the window."""
    return {
        "c_index": f"C-index (Wolbers, {window} y)",
        "auc_10y": f"AUC at {window} years",
        "o_e": "Observed / expected",
        "calibration_slope": "Calibration slope",
        "mae_vs_true_risk": "Mean absolute error vs true risk",
    }


def _est(m: dict[str, float]) -> str:
    return f"{m['estimate']:.4f} ({m['ci_low']:.4f}–{m['ci_high']:.4f})"


def render_evaluation(report: dict[str, Any], record: dict[str, Any]) -> str:
    sel = report["selected_model"]
    who = report["who_comparison"]
    w, landmark = report.get("window_years", 10), report.get("landmark", 0)
    METRICS = _metric_labels(w)  # noqa: N806 - table of labels
    title = (
        "# 10-year cohort model — final evaluation (T-15.5)"
        if landmark == 0
        else f"# Landmark model from the year-{landmark} visit — {w}-year risk (T-15.7)"
    )
    lines = [
        title,
        "",
        f"> {report['label']}. Results describe simulated people, not real patients (D-048).",
        "",
        f"Model `{report['model_version']}` — **{NAMES[report['selected']]}**"
        f"{', recalibrated on the calibration split' if report['recalibrated'] else ''}. "
        f"Test split read once: {report['test_people']:,} people, {report['test_cvd_events']:,} first MI or stroke.",
        "",
        "## Model selection on the validation split (T-15.2)",
        "",
        f"| Model | Integrated Brier | Brier {w} y | AUC {w} y | C-index | O/E | Slope |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, s in record["validation"].items():
        mark = " **(selected)**" if name == record["selected"] else ""
        cal = s["calibration"]
        lines.append(
            f"| {NAMES[name]}{mark} | {s['integrated_brier']} | {s['brier_10y']} | {s['auc_10y']} "
            f"| {s['c_index']} | {cal['o_e']} | {cal['slope']} |"
        )
    cs = record["calibration_split"]
    lines += [
        "",
        f"Rule: {record['selection_rule']}. Calibration split: intercept {cs['intercept']}, "
        f"slope {cs['slope']}; recalibrated: {'yes' if cs['recalibrated'] else 'no (within the configured band)'}.",
        "",
        "## Test split (estimate, 95 % bootstrap interval)",
        "",
        "| Measure | Selected model |",
        "|---|---|",
    ]
    lines += [f"| {label} | {_est(sel[key])} |" for key, label in METRICS.items()]
    lines += [
        f"| Integrated Brier score | {sel['integrated_brier']} |",
        "",
        f"True risk (the estimand): mean {report['true_risk']['mean']:.4f}; "
        f"{report['true_risk']['paths_per_person']} simulated paths per person, "
        f"median Monte Carlo SE {report['true_risk']['median_monte_carlo_se']}. "
        f"The dummy model's error vs true risk is {report['dummy_mae_vs_true_risk']:.4f}.",
        "",
        f"## Calibration at {w} years (test)",
        "",
        "| Risk group | People | Predicted | Observed (Aalen–Johansen) |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {g['group']} | {g['people']:,} | {g['predicted']:.4f} | {g['observed']:.4f} |"
        for g in report["calibration"]["by_group"]
    ]
    if who:
        lines += [
            "",
            f"## WHO 2019 South Asia engine vs the selected model, same {who['rows']:,} people ({who['ages']}) (T-15.4)",
            "",
            "| Measure | WHO 2019 South Asia | Selected model |",
            "|---|---|---|",
        ]
        lines += [
            f"| {label} | {_est(who['who_2019_south_asia'][key])} | {_est(who['selected_model'][key])} |"
            for key, label in METRICS.items()
        ]
    else:
        lines += [
            "",
            f"No WHO comparison here: the WHO engine predicts exactly 10 years, and this window is {w} years.",
        ]
    lines += [
        "",
        "## Subgroups (test)",
        "",
        f"| By | Group | People | Events | C-index | AUC {w} y | O/E | MAE vs truth |",
        "|---|---|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {s['by']} | {s['group']} | {s['people']:,} | {s['cvd_events']:,} | {s['c_index']} "
        f"| {s['auc_10y']} | {s['o_e']} | {s['mae_vs_true_risk']} |"
        for s in report["subgroups"]
    ]
    lines += [
        "",
        "## Illustrative thresholds (reporting only — no threshold is used to decide anything)",
        "",
        f"| Predicted {w}-y risk ≥ | Share of people | Sensitivity | Specificity |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {t['threshold']:.0%} | {t['share_flagged']:.1%} | {t['sensitivity']:.1%} | {t['specificity']:.1%} |"
        for t in report["illustrative_thresholds"]
    ]
    if report["explanation"]:
        lines += [
            "",
            "## What drives the predictions (5,000 test people; contributions to the CVD log-hazard / log-odds)",
            "",
            "| Feature | Mean absolute contribution | Direction |",
            "|---|---|---|",
        ]
        lines += [
            f"| {e['feature']} | {e['mean_abs_contribution']} | {e['direction']} |"
            for e in report["explanation"]
        ]
    return "\n".join(lines) + "\n"


def _landmark_section(landmarks: list[dict[str, Any]]) -> str:
    if not landmarks:
        return ""
    rows = "\n".join(
        f"| Year {r['landmark']} visit | next {r['window_years']} years | {r['test_people']:,} | "
        f"{NAMES[r['selected']]} | {_est(r['selected_model']['c_index'])} | "
        f"{_est(r['selected_model']['o_e'])} | {_est(r['selected_model']['mae_vs_true_risk'])} |"
        for r in landmarks
    )
    return f"""## Predictions from later visits (landmark models, T-15.7)

Using the measurements of a later visit, these models predict the risk over the rest of the 10 years for people still followed at that visit. Year 10 is the end of follow-up, so there is nothing after it to predict or check.

| From | Window | Test people | Model | C-index | O/E | Error vs true risk |
|---|---|---|---|---|---|---|
{rows}

"""


def render_model_card(
    report: dict[str, Any], record: dict[str, Any], landmarks: list[dict[str, Any]] | None = None
) -> str:
    sel = report["selected_model"]
    landmarks = landmarks or []
    return f"""# Model card — 10-year cohort model

> {report["label"]}. Not for clinical use. Shown only on the Model & Data page and in the report, never on Home (OQ-15, D-052).

| Item | Value |
|---|---|
| Version | `{report["model_version"]}` |
| Model | {NAMES[report["selected"]]}{" (recalibrated)" if report["recalibrated"] else ""} |
| Predicts | Probability of a first heart attack or stroke within {record["horizon_years"]} years, with death from other causes competing |
| Inputs (baseline visit) | {", ".join(record["features"])} |
| Training data | Simulated Indian cohort, train split {record["split_counts"]["train"]:,} people; selection on validation ({record["split_counts"]["validation"]:,}), calibration on calibration ({record["split_counts"]["calibration"]:,}) |
| Test result | C-index {_est(sel["c_index"])}; AUC 10 y {_est(sel["auc_10y"])}; O/E {_est(sel["o_e"])}; error vs true risk {_est(sel["mae_vs_true_risk"])} |
| Known truth | Every simulated person's true 10-year risk is known; the model's average error against it is reported above |
| Comparator | WHO 2019 South Asia laboratory model on the same people aged 40–74 (see evaluation.md) |

{_landmark_section(landmarks)}## Intended use
Research and teaching: showing how a 10-year prediction model is built, validated against a known truth, and compared with the WHO engine on Indian-like data.

## Not intended for
Deciding anything about a real person. The cohort is simulated from published Indian figures and stated assumptions (docs/26 §5); real cohorts can differ.

## Limits
- Parameters at assumption level: diabetes prevalence, MI : stroke split of new events, risk-factor correlations, statin use, dropout, treatment effect (docs/26 §5).
- Not simulated: diastolic BP, BMI, glucose, smokeless tobacco.
- About 30 % dropout over 10 years, handled by censoring weights.
- The generator uses the INTERHEART / INTERSTROKE relative risks, so a model that recovers them is expected to do well. The WHO engine was built on other cohorts and is an independent comparator.
"""


def write_reports(
    settings: Settings, report: dict[str, Any], record: dict[str, Any], suffix: str = ""
) -> None:
    out = settings.reports_dir / "cohort"
    (out / f"evaluation{suffix}.md").write_text(render_evaluation(report, record), "utf-8")
    write_model_card(settings)


def write_model_card(settings: Settings) -> None:
    """One model card: the baseline model plus a summary of every evaluated landmark model.

    Rebuilt from the saved evaluation files only (the test split is not read again).
    """
    import json

    out = settings.reports_dir / "cohort"
    base = out / "evaluation.json"
    if not base.is_file():
        return
    report = json.loads(base.read_text("utf-8"))
    record = json.loads((out / "model_comparison.json").read_text("utf-8"))
    landmarks = sorted(
        (json.loads(p.read_text("utf-8")) for p in out.glob("evaluation_L*.json")),
        key=lambda r: r["landmark"],
    )
    (out / "model_card.md").write_text(render_model_card(report, record, landmarks), "utf-8")
