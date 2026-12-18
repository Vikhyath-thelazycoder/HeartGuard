"""Data-quality report (FR-DQ-01, T-3.4, docs/04 §9).

Built from the extract manifests, the cleaning manifest, the model frame and the leakage
audit; written as ``reports/data_quality/data_quality.json`` (served to the Model & Data
page) plus ``data_quality.md`` and ``leakage_audit.json``. Counts are reconciled before
anything is written.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from heartguard.config.datasets import DatasetSourcesConfig, FeatureSchema
from heartguard.config.settings import Settings
from heartguard.contracts.data_quality import CountRow, DataQualityReport
from heartguard.data import cleaning, ingestion, leakage_audit, profiling, validation
from heartguard.errors import DataValidationError, LeakageError, ProvenanceError

REPORT_DIR = Path("data_quality")
DATASET_VERSION = "nfhs5-v1"
RECORD_COUNT_RULE = (
    "D-045: no fixed record-count target; every usable labelled record is used. Only rows "
    "whose heart-disease answer is missing or 'don't know' (or whose interview was "
    "incomplete) are excluded."
)
LIMITATIONS = (
    "The target is self-reported current heart disease (how common it is now), not a 10-year "
    "incidence; the model describes association, not personal future risk.",
    "Ages covered: women 15-49, men 15-54. Results do not describe older adults.",
    "Behaviour and measurements are recorded after any diagnosis (reverse causation; see the "
    "leakage audit's L7 notes).",
    "Glucose is a random (non-fasting) finger-prick value; 499 means 499 mg/dL or more.",
    "Men were interviewed in a subsample of households (about 1 in 7 respondents is a man).",
)


def _link_fields(schema: FeatureSchema, source_id: str) -> tuple[str, ...]:
    link = schema.link_for(source_id)
    return link.fields if link is not None else ()


def _sum_files(by_file: dict[str, dict[str, int]], group: str) -> int:
    return sum(by_file.get(group, {}).values())


def build_report(
    settings: Settings, sources: DatasetSourcesConfig, schema: FeatureSchema
) -> DataQualityReport:
    """Build, reconcile and write the data-quality report and the leakage audit."""
    manifest = cleaning.read_cleaning_manifest(settings)
    frame = cleaning.read_model_frame(settings)
    if len(frame) != manifest.retained_rows:
        raise DataValidationError("model frame rows differ from the cleaning manifest")
    if manifest.input_total != manifest.retained_rows + sum(manifest.exclusions.values()):
        raise DataValidationError("input rows != retained + excluded")

    audit = leakage_audit.run_audit(schema, frame)
    if audit.blocking_failures:
        raise LeakageError("; ".join(f"{c.id}: {c.detail}" for c in audit.blocking_failures))

    women, men = manifest.input_rows.get("women", 0), manifest.input_rows.get("men", 0)
    counts = [CountRow(stage="records extracted", women=women, men=men, total=women + men)]
    for reason in sorted(manifest.exclusions):
        w = manifest.exclusions_by_file.get("women", {}).get(reason, 0)
        m = manifest.exclusions_by_file.get("men", {}).get(reason, 0)
        counts.append(CountRow(stage=f"excluded: {reason}", women=w, men=m, total=w + m))
    rw, rm = manifest.retained_by_file.get("women", 0), manifest.retained_by_file.get("men", 0)
    counts.append(CountRow(stage="usable labelled records", women=rw, men=rm, total=rw + rm))
    if (
        women - _sum_files(manifest.exclusions_by_file, "women") != rw
        or men - _sum_files(manifest.exclusions_by_file, "men") != rm
    ):
        raise DataValidationError("per-file counts do not reconcile")

    features = list(manifest.model_features)
    warnings, failures = validation.missingness_problems(frame, features)
    if failures:
        raise DataValidationError("model features fail missingness checks: " + "; ".join(failures))
    for link in manifest.links:
        if link.status == "not_available":
            fields = ", ".join(_link_fields(schema, link.source_id))
            warnings.append(
                f"{link.source_id} not registered: {fields} "
                f"missing for all {link.rows_in_target} rows of {link.into}"
            )
    for group in ("women", "men"):
        part = frame[frame["respondent_file"] == group]
        for name in features:
            rate = float(part[name].isna().mean()) if len(part) else 0.0
            if rate > validation.MISSING_FAIL:
                warnings.append(
                    f"{name} is {rate:.0%} missing among {group} (structural missingness)"
                )

    source_rows: list[dict[str, str | int]] = []
    for source in sources.sources:
        try:
            extract = ingestion.read_extract_manifest(settings, source)
        except ProvenanceError:  # a linked file may not be downloaded yet
            continue
        source_rows.append(
            {
                "id": source.id,
                "name": source.name,
                "published_records": source.expected_records,
                "extracted_records": extract.row_count,
                "count_check": extract.count_check.status,
                "sha256": extract.source_sha256,
            }
        )

    report = DataQualityReport(
        dataset_version=DATASET_VERSION,
        feature_schema_version=schema.schema_version,
        feature_schema_status=schema.status,
        sources=tuple(source_rows),
        counts=tuple(counts),
        usable_labelled_records=manifest.retained_rows,
        record_count_rule=RECORD_COUNT_RULE,
        exclusions=manifest.exclusions,
        value_cleaning=manifest.value_cleaning,
        links=manifest.links,
        target=profiling.target_distribution(frame, schema),
        model_features=manifest.model_features,
        profiles=profiling.profiles(frame, schema),
        warnings=tuple(warnings),
        leakage=audit,
        limitations=LIMITATIONS,
        created_at=datetime.now(UTC),
    )
    out_dir = settings.reports_dir / REPORT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    ingestion._write_json_atomic(out_dir / "data_quality.json", report)
    ingestion._write_json_atomic(out_dir / "leakage_audit.json", audit)
    (out_dir / "data_quality.md").write_text(render_markdown(report), encoding="utf-8")
    return report


def render_markdown(report: DataQualityReport) -> str:
    """Human-readable summary of the report (committed; holds aggregates only)."""
    lines = [
        f"# Data-quality report — {report.dataset_version}",
        "",
        f"Feature schema v{report.feature_schema_version} ({report.feature_schema_status}) · "
        f"generated {report.created_at:%Y-%m-%d %H:%M} UTC",
        "",
        f"**Usable labelled records: {report.usable_labelled_records:,}** — "
        f"{report.record_count_rule}",
        "",
        "## Counts",
        "",
        "| Stage | Women | Men | Total |",
        "|---|---:|---:|---:|",
        *[f"| {c.stage} | {c.women:,} | {c.men:,} | {c.total:,} |" for c in report.counts],
        "",
        "## Target: currently has heart disease",
        "",
        "| Group | Yes | No | Yes % | Yes % (survey-weighted) |",
        "|---|---:|---:|---:|---:|",
        *[
            f"| {t.group} | {t.positive:,} | {t.negative:,} | {t.positive_pct} | "
            f"{t.weighted_positive_pct} |"
            for t in report.target
        ],
        "",
        "## Values set to missing during cleaning",
        "",
        "| Field | File | Reason | Count |",
        "|---|---|---|---:|",
        *[
            f"| {v.field} | {v.respondent_file} | {v.reason} | {v.count:,} |"
            for v in report.value_cleaning
        ],
        "",
        "## Links",
        "",
        *[
            f"- {link.source_id} → {link.into}: {link.status}, "
            f"{link.rows_matched:,} of {link.rows_in_target:,} rows matched"
            for link in report.links
        ],
        "",
        "## Model features (all respondents)",
        "",
        "| Feature | Missing % | Mean | Median | 1st–99th pct | Share yes |",
        "|---|---:|---:|---:|---|---:|",
    ]
    by_name = {p.column: p for p in report.profiles["all"]}
    for name in report.model_features:
        p = by_name[name]
        spread = f"{p.p1}–{p.p99}" if p.p1 is not None else ""
        cats = f" {p.categories}" if p.categories else ""
        lines.append(
            f"| {name}{cats} | {p.missing_pct} | {p.mean if p.mean is not None else ''} | "
            f"{p.median if p.median is not None else ''} | {spread} | "
            f"{p.share_yes if p.share_yes is not None else ''} |"
        )
    lines += [
        "",
        "## Leakage audit",
        "",
        "| Check | Kind | Status | Detail |",
        "|---|---|---|---|",
        *[
            f"| {c.id} {c.title} | {c.kind} | **{c.status}** | {c.detail} |"
            for c in report.leakage.checks
        ],
        "",
        "Single-feature ROC-AUC: "
        + ", ".join(f"{a.feature} {a.auc}" for a in report.leakage.single_feature_auc),
        "",
        "### Reverse-causation notes (L7)",
        "",
        *[f"- **{k}**: {v}" for k, v in report.leakage.reverse_causation_notes.items()],
        "",
    ]
    if report.warnings:
        lines += ["## Warnings", "", *[f"- {w}" for w in report.warnings], ""]
    lines += ["## Limitations", "", *[f"- {item}" for item in report.limitations], ""]
    return "\n".join(lines)
