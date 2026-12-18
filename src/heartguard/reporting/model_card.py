"""Model card (T-6.6, docs/21): filled only from the manifest and report files.

Sections marked ✍ carry reviewed standard text plus the numbers that support them; a person must
still read them before Gate E. Nothing here is typed in by hand.
"""

# ruff: noqa: E501 — prose template lines are kept whole for readability
from __future__ import annotations

import json
from typing import Any

from heartguard.config.datasets import FeatureSchema
from heartguard.config.settings import Settings
from heartguard.contracts.data_quality import CleaningManifest
from heartguard.contracts.ml import (
    CalibrationReport,
    FinalEvaluation,
    ModelComparison,
    ModelManifest,
    SplitManifest,
)
from heartguard.data import cleaning, splitting
from heartguard.models import build, evaluate, registry, train

MODEL_CARD_FILE = "model_card.md"


def _fmt(value: Any, digits: int = 4) -> str:
    return (
        "—" if value is None else f"{value:.{digits}f}" if isinstance(value, float) else str(value)
    )


def _load(path: Any, model: Any) -> Any:
    return model.model_validate_json(path.read_text(encoding="utf-8")) if path.is_file() else None


def render(
    manifest: ModelManifest,
    schema: FeatureSchema,
    clean: CleaningManifest,
    split: SplitManifest,
    comparison: ModelComparison | None,
    calib: CalibrationReport | None,
    final: FinalEvaluation | None,
    reverse_notes: dict[str, str],
) -> str:
    split_rows = {c.split: c for c in split.counts if c.group == "all"}
    lines = [
        f"# Model card — HeartGuard `{manifest.model_version}`",
        "",
        "> Generated from `artifacts/models/{v}/manifest.json` and `reports/` files. Sections marked ✍ "
        "need human review before Gate E.".replace("{v}", manifest.model_version),
        "",
        "## 1. Model purpose ✍",
        "HeartGuard's NFHS-5 machine-learning model estimates how likely an Indian respondent with these "
        "values is to report *already having* heart disease. The user-facing 10-year risk comes from the "
        "separate WHO 2019 South-Asia engine. This model is **not a diagnostic tool** and not a future-risk "
        "estimate.",
        "",
        "## 2. Target",
        f"- NFHS-5 item `{schema.target.sources['nfhs5_women_ir'].variable}` (women) / "
        f"`{schema.target.sources['nfhs5_men_mr'].variable}` (men): currently has heart disease; yes = 1, "
        'no = 0; "don\'t know" excluded.',
        "- Binary, self-reported, cross-sectional.",
        "",
        "## 3. Intended users",
        "Students, faculty evaluators, developers and researchers, and users exploring a labelled "
        "educational prototype.",
        "",
        "## 4. Dataset",
        f"- NFHS-5 women {clean.input_rows.get('women', 0):,} + men {clean.input_rows.get('men', 0):,} "
        f"records; dataset version `{manifest.dataset_version}`.",
        f"- Retained labelled rows: {clean.retained_rows:,}; exclusions: "
        + ", ".join(f"{k} {v:,}" for k, v in clean.exclusions.items())
        + ".",
        f"- Split `{split.split_id}` (seed {split.seed}): "
        + ", ".join(
            f"{n} {split_rows[n].rows:,} ({split_rows[n].prevalence_pct}% positive)"
            for n in ("train", "validation", "calibration", "test")
        )
        + ".",
        f"- Features (schema v{manifest.feature_schema_version}): {', '.join(manifest.feature_names_in)}.",
        "",
        "## 5. Training methodology",
        f"- Algorithm `{manifest.algorithm}`; hyperparameters `{json.dumps(manifest.hyperparameters)}`.",
        f"- Tuning: {manifest.tuning_summary.get('tried')} configurations, "
        f"{manifest.tuning_summary.get('tuning_folds')}-fold CV on a subsample; comparison by "
        f"{manifest.tuning_summary.get('comparison_folds')}-fold out-of-fold log loss on train + validation "
        f"({manifest.tuning_summary.get('selection_method')}, D-046).",
        f"- Final fit on {manifest.training_rows:,} rows; seed {manifest.random_seed}.",
    ]
    if comparison:
        lines += [
            "",
            "| Candidate | Log loss | ROC-AUC | PR-AUC | Brier |",
            "|---|---:|---:|---:|---:|",
        ]
        for row in comparison.rows:
            m = row.metrics
            lines.append(
                f"| {row.candidate}{' (selected)' if row.candidate == comparison.selected else ''} | "
                f"{_fmt(m.log_loss if m else None, 5)} | {_fmt(m.roc_auc if m else None)} | "
                f"{_fmt(m.pr_auc if m else None)} | {_fmt(m.brier if m else None, 5)} |"
            )
    lines += ["", "## 6. Metrics (test set, evaluated once)"]
    if final:
        lines += [
            f"Evaluated {final.evaluated_at:%Y-%m-%d} on {final.test_rows:,} rows "
            f"({final.test_positives:,} positive); bootstrap {final.bootstrap['resamples']} resamples."
            + (" **Re-evaluation recorded.**" if final.reevaluation else ""),
            "",
            "| Metric | Value | 95% CI |",
            "|---|---:|---|",
        ]
        lines += [
            f"| {m.name} | {_fmt(m.value)} | {_fmt(m.ci_low)} – {_fmt(m.ci_high)} |"
            for m in final.metrics
        ]
        lines += [
            "",
            f"Majority-class accuracy (always 'no'): {final.majority_class_accuracy:.4f}.",
            f"Survey-weighted: Brier {_fmt(final.weighted_metrics.get('brier'), 5)}, "
            f"ROC-AUC {_fmt(final.weighted_metrics.get('roc_auc'))}.",
        ]
        if final.heldout_states:
            h = final.heldout_states
            lines += [
                f"Held-out states {list(h.states)}: ROC-AUC {_fmt(h.metrics.roc_auc)}, log loss "
                f"{_fmt(h.metrics.log_loss, 5)} on {h.evaluation_rows:,} rows. {h.note}"
            ]
    else:
        lines.append("Not yet evaluated (`heartguard evaluate final`).")
    lines += ["", "## 7. Calibration"]
    if calib:
        lines.append(
            f"Method `{calib.method}`, fitted on the calibration split only; development ECE "
            f"before/after {calib.before.ece:.5f} / {calib.after.ece:.5f}."
        )
        lines += [
            "",
            "| Threshold | Value | Sensitivity | Specificity | Precision |",
            "|---|---:|---:|---:|---:|",
        ]
        lines += [
            f"| {t.name} | {t.threshold:.4f} | {t.sensitivity:.3f} | {t.specificity:.3f} | "
            f"{_fmt(t.precision, 3)} |"
            for t in calib.thresholds
        ]
        lines.append(f"\n{calib.threshold_note}")
    lines += [
        "",
        "## 8. Limitations ✍",
        *[f"- {item}" for item in evaluate.LIMITATIONS],
        "- Reverse-causation notes (L7):",
        *[f"  - **{k}**: {v}" for k, v in reverse_notes.items()],
        "",
        "## 9. Population considerations ✍",
    ]
    if final:
        lines += [
            "| Subgroup | Rows | Positives | ROC-AUC | Brier | Mean predicted − observed |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        lines += [
            f"| {g.name} | {g.rows:,} | {g.positives:,} | "
            + (
                "withheld (< 100 positives) | | |"
                if g.suppressed
                else f"{_fmt(g.roc_auc)} | {_fmt(g.brier, 5)} | {_fmt(g.calibration_in_the_large, 5)} |"
            )
            for g in final.subgroups
        ]
        lines.append(
            "\nDifferences between groups are described, not explained; they are not causal."
        )
    lines += [
        "",
        "## 10. Known risks ✍",
        "Misreading the output as personal future risk; use outside ages 15–54; false reassurance from "
        "a low value; reading What-If changes as treatment effects.",
        "",
        "## 11. Prohibited interpretations",
        "Not a diagnosis. Not future risk. SHAP values are not causes. What-If is not an intervention "
        "effect. Thresholds are experimental, not clinical. Calibration does not imply clinical validity.",
        "",
        "## 12. Provenance",
        f"- Git commit `{manifest.git_commit}`; created {manifest.created_at:%Y-%m-%d %H:%M} UTC.",
        "- Artifact SHA-256: "
        + ", ".join(f"`{k}` {v[:16]}…" for k, v in manifest.artifact_hashes.items()),
        "- Libraries: " + ", ".join(f"{k} {v}" for k, v in manifest.library_versions.items()),
        "",
    ]
    return "\n".join(lines)


def write_model_card(settings: Settings, schema: FeatureSchema, version: str | None = None) -> str:
    version = version or registry.active_version(settings)
    if version is None:
        from heartguard.errors import ArtifactError

        raise ArtifactError("no model version given and no active model")
    manifest = registry.read_manifest(settings, version)
    folder = build.final_dir(settings, version)
    comparison = _load(
        train.experiments_dir(settings) / manifest.tuning_summary["run_id"] / train.COMPARISON_FILE,
        ModelComparison,
    )
    calib = _load(folder / build.CALIBRATION_FILE, CalibrationReport)
    final = _load(folder / evaluate.EVALUATION_FILE, FinalEvaluation)
    audit_path = settings.reports_dir / "data_quality" / "leakage_audit.json"
    notes = (
        json.loads(audit_path.read_text("utf-8"))["reverse_causation_notes"]
        if audit_path.is_file()
        else {}
    )
    text = render(
        manifest,
        schema,
        cleaning.read_cleaning_manifest(settings),
        splitting.read_split_manifest(settings),
        comparison,
        calib,
        final,
        notes,
    )
    for target in (folder, build.final_dir(settings)):
        target.mkdir(parents=True, exist_ok=True)
        (target / MODEL_CARD_FILE).write_text(text, encoding="utf-8")
    return text
