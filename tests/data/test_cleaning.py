"""Cleaning, harmonization, validation, leakage audit and data-quality report (T-3.1-T-3.4).

Every frame here is SYNTHETIC: interim extracts are written directly with known codes so
each rule's effect can be counted exactly.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import pytest

from heartguard.config import Settings
from heartguard.config.datasets import DatasetSourcesConfig, FeatureSchema
from heartguard.contracts.data_quality import DataQualityReport
from heartguard.contracts.manifests import CountCheck, ExtractManifest
from heartguard.data import cleaning, harmonization, ingestion, leakage_audit, validation
from heartguard.errors import DataValidationError, ExcessiveExclusionError, ProvenanceError
from heartguard.reporting.data_quality_report import build_report

from .conftest import MEN, SYNTHETIC_ROWS, WOMEN

pytestmark = pytest.mark.data
HOUSEHOLD = "nfhs5_household_pr"
N = SYNTHETIC_ROWS  # rows per respondent file


def _base(schema: FeatureSchema, source_id: str, rows: int = N) -> pd.DataFrame:
    """Valid raw codes for every mapped column."""
    rng = np.random.default_rng(7 if source_id == WOMEN else 8)
    frame = pd.DataFrame(index=range(rows))
    file = "women" if source_id == WOMEN else "men"
    for name in schema.columns_for(source_id).values():
        if name == schema.key_field:
            frame[name] = [f"SYNTH-{file}-{i:04d}" for i in range(rows)]
        elif name == schema.target.name:
            frame[name] = np.where(np.arange(rows) % 5 == 0, 1.0, 0.0)
        elif name == "interview_result":
            frame[name] = 1.0
        elif name == "cluster":
            frame[name] = 100.0 + np.arange(rows) // 5
        elif name == "household":
            frame[name] = 1.0 + np.arange(rows) % 5
        elif name == "line_number":
            frame[name] = 1.0 if file == "women" else 2.0
        elif name == "sample_weight":
            frame[name] = 1_000_000.0
        elif name == "age_years":
            frame[name] = rng.integers(15, 50, rows).astype(float)
        elif name.startswith("systolic_bp"):
            frame[name] = rng.integers(100, 160, rows).astype(float)
        elif name.startswith("diastolic_bp"):
            frame[name] = rng.integers(60, 95, rows).astype(float)
        elif name == "random_glucose":
            frame[name] = rng.integers(80, 200, rows).astype(float)
        elif name == "weight_kg":
            frame[name] = rng.integers(400, 800, rows).astype(float)  # 40.0-80.0 kg
        elif name == "height_cm":
            frame[name] = rng.integers(1450, 1750, rows).astype(float)
        elif name == "bmi":
            frame[name] = rng.integers(1800, 3000, rows).astype(float)  # 18.00-30.00
        else:
            rule = schema.field(name).cleaning
            allowed = rule.allowed_raw_codes(source_id) if rule else None
            codes = (
                sorted(allowed - {float(c) for c in rule.missing_codes})
                if rule and allowed
                else [1.0]
            )
            frame[name] = rng.choice(codes, rows).astype(float)
    frame["respondent_file"] = file
    return frame


def _write_extract(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    source_id: str,
    frame: pd.DataFrame,
) -> None:
    """Write an interim extract + manifest exactly as ingestion would."""
    source = sources.get(source_id)
    out = ingestion.interim_dir(settings)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{source.extract_stem}.parquet"
    frame.to_parquet(path, index=False)
    columns = {canonical: raw for raw, canonical in schema.columns_for(source_id).items()}
    manifest = ExtractManifest(
        source_id=source_id,
        source_sha256="0" * 64,
        feature_schema_version=schema.schema_version,
        respondent_file=source.respondent_file,
        columns=columns,
        output_file=path.name,
        output_sha256=ingestion.sha256_file(path),
        row_count=len(frame),
        count_check=CountCheck(
            expected=len(frame), expected_source="synthetic", measured=len(frame), status="match"
        ),
        key_unique=True,
        duplicate_key_rows=0,
        target_value_counts={},
        interview_result_counts={},
        peak_rss_bytes=0,
        elapsed_seconds=0.0,
        extracted_at=pd.Timestamp.now(tz="UTC").to_pydatetime(),
    )
    ingestion._write_json_atomic(out / f"{source.extract_stem}.json", manifest)


Edit = Callable[[pd.DataFrame], None]


@pytest.fixture
def build(
    settings: Settings, sources: DatasetSourcesConfig, schema: FeatureSchema
) -> Callable[..., Any]:
    def _build(women: Edit | None = None, men: Edit | None = None, household: bool = False) -> Any:
        frames = {WOMEN: _base(schema, WOMEN), MEN: _base(schema, MEN)}
        for source_id, edit in ((WOMEN, women), (MEN, men)):
            if edit is not None:
                edit(frames[source_id])
            _write_extract(settings, sources, schema, source_id, frames[source_id])
        if household:
            pr = frames[MEN][["cluster", "household", "line_number"]].copy()
            pr["weight_kg"], pr["height_cm"], pr["bmi"] = 700.0, 1700.0, 2422.0
            pr.loc[0, "bmi"] = 9998.0  # flagged
            other = pr.copy()
            other["line_number"] = 9.0  # a household member who was not interviewed
            pr = pd.concat([pr.iloc[:-3], other], ignore_index=True)  # 3 men have no roster line
            pr["respondent_file"] = "household"
            _write_extract(settings, sources, schema, HOUSEHOLD, pr)
            raw = ingestion.raw_dir(settings, sources.get(HOUSEHOLD))
            raw.mkdir(parents=True, exist_ok=True)
            (raw / ingestion.SOURCE_RECORD_FILE).write_text("{}")
        return cleaning.build_model_frame(settings, sources, schema)

    return _build


def _counts(manifest: Any, field: str, reason: str, group: str | None = None) -> int:
    return sum(
        v.count
        for v in manifest.value_cleaning
        if v.field == field and v.reason == reason and (group is None or v.respondent_file == group)
    )


# --- rows ---------------------------------------------------------------------------------


def test_rows_reconcile_and_every_exclusion_has_a_reason(
    build: Callable[..., Any], settings: Settings
) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[[1, 2], "heart_disease_current"] = 8.0  # don't know
        f.loc[3, "heart_disease_current"] = np.nan

    def men(f: pd.DataFrame) -> None:
        f.loc[1, "heart_disease_current"] = 8.0

    m = build(women, men)
    assert m.input_rows == {"women": N, "men": N}
    assert m.exclusions == {"target_dont_know": 3, "target_missing": 1}
    assert m.exclusions_by_file == {
        "women": {"target_dont_know": 2, "target_missing": 1},
        "men": {"target_dont_know": 1},
    }
    assert m.retained_rows == 2 * N - 4 == m.input_total - sum(m.exclusions.values())
    excluded = pd.read_parquet(cleaning.processed_dir(settings) / m.exclusions_file)
    assert len(excluded) == 4 and excluded["reason"].notna().all()
    frame = cleaning.read_model_frame(settings)
    assert len(frame) == m.retained_rows
    assert set(frame["heart_disease_current"].unique()) <= {0.0, 1.0}


def test_identical_answers_from_different_people_are_kept(build: Callable[..., Any]) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[1, f.columns.difference(["record_id"])] = f.loc[
            0, f.columns.difference(["record_id"])
        ]

    assert build(women).retained_rows == 2 * N


def test_duplicate_record_keys_stop_the_run(build: Callable[..., Any]) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[1, "record_id"] = f.loc[0, "record_id"]

    with pytest.raises(DataValidationError, match="raw"):
        build(women)


def test_a_rule_removing_more_than_5_percent_must_be_acknowledged(
    build: Callable[..., Any],
) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[:9, "heart_disease_current"] = 8.0  # 10 of 100 rows

    with pytest.raises(ExcessiveExclusionError, match="target_dont_know"):
        build(women)


def test_an_acknowledged_large_exclusion_runs(
    data_root: Any, settings: Settings, sources: DatasetSourcesConfig
) -> None:
    from heartguard.config.datasets import load_feature_schema

    path = data_root / "configs" / "feature_schema.yaml"
    path.write_text(
        path.read_text().replace(
            "acknowledged_exclusions: {}",
            "acknowledged_exclusions: {target_dont_know: synthetic test}",
        )
    )
    schema = load_feature_schema(settings)
    women = _base(schema, WOMEN)
    women.loc[:9, "heart_disease_current"] = 8.0
    _write_extract(settings, sources, schema, WOMEN, women)
    _write_extract(settings, sources, schema, MEN, _base(schema, MEN))
    assert cleaning.build_model_frame(settings, sources, schema).exclusions == {
        "target_dont_know": 10
    }


def test_undocumented_codes_are_rejected_by_raw_validation(build: Callable[..., Any]) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[0, "has_diabetes"] = 5.0

    with pytest.raises(DataValidationError, match="raw:nfhs5_women_ir"):
        build(women)


def test_extracts_from_an_older_schema_are_refused(
    settings: Settings, sources: DatasetSourcesConfig, schema: FeatureSchema
) -> None:
    _write_extract(settings, sources, schema, WOMEN, _base(schema, WOMEN))
    _write_extract(settings, sources, schema, MEN, _base(schema, MEN))
    path = ingestion.interim_dir(settings) / "nfhs5_women_extract.json"
    data = json.loads(path.read_text())
    data["feature_schema_version"] = 0
    path.write_text(json.dumps(data))
    with pytest.raises(ProvenanceError, match="re-run `heartguard data extract`"):
        cleaning.build_model_frame(settings, sources, schema)


# --- values -------------------------------------------------------------------------------


def test_dhs_codes_become_missing_and_are_counted(
    build: Callable[..., Any], settings: Settings
) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[0, "systolic_bp_1"] = 994.0  # refused
        f.loc[1, "random_glucose"] = 998.0  # not tested
        f.loc[2, "random_glucose"] = 499.0  # 499 or more: kept
        f.loc[3, "has_diabetes"] = 8.0  # don't know
        f.loc[4, "bmi"] = 9998.0  # flagged
        f.loc[5, "weight_kg"] = 9995.0  # refused

    m = build(women)
    frame = cleaning.read_model_frame(settings).set_index("record_id")
    assert _counts(m, "systolic_bp_1", "refused") == 1
    assert _counts(m, "random_glucose", "not_tested") == 1
    assert _counts(m, "random_glucose", "top_coded") == 1
    assert _counts(m, "has_diabetes", "dont_know") == 1
    assert _counts(m, "bmi", "flagged") == 1
    assert pd.isna(frame.loc["SYNTH-women-0000", "systolic_bp_1"])
    assert frame.loc["SYNTH-women-0002", "random_glucose"] == 499.0
    assert pd.isna(frame.loc["SYNTH-women-0004", "bmi"])


def test_implied_decimals_are_scaled(build: Callable[..., Any], settings: Settings) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[0, ["weight_kg", "height_cm", "bmi"]] = [523.0, 1561.0, 2146.0]

    build(women)
    row = cleaning.read_model_frame(settings).set_index("record_id").loc["SYNTH-women-0000"]
    assert row["weight_kg"] == pytest.approx(52.3)
    assert row["height_cm"] == pytest.approx(156.1)
    assert row["bmi"] == pytest.approx(21.46)


def test_impossible_values_become_missing_without_outlier_removal(
    build: Callable[..., Any], settings: Settings
) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[0, "systolic_bp_2"] = 0.0  # impossible
        f.loc[1, "systolic_bp_2"] = 255.0  # very high but possible: kept
        f.loc[1, "diastolic_bp_2"] = 140.0
        f.loc[2, ["systolic_bp_3", "diastolic_bp_3"]] = [90.0, 95.0]  # diastolic >= systolic

    m = build(women)
    frame = cleaning.read_model_frame(settings).set_index("record_id")
    assert _counts(m, "systolic_bp_2", "implausible") == 1
    assert pd.isna(frame.loc["SYNTH-women-0000", "systolic_bp_2"])
    assert pd.isna(frame.loc["SYNTH-women-0000", "diastolic_bp_2"])  # its pair goes too
    assert frame.loc["SYNTH-women-0001", "systolic_bp_2"] == 255.0
    assert _counts(m, "systolic_bp_3", "bp_inconsistent") == 1
    assert (
        frame.loc[["SYNTH-women-0002"], ["systolic_bp_3", "diastolic_bp_3"]].isna().all(axis=None)
    )


def test_women_and_men_codes_mean_the_same_after_cleaning(
    build: Callable[..., Any], settings: Settings
) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[0, "smokes_bidis"] = 2.0  # some days -> 1
        f.loc[1, "smokes_bidis"] = 3.0  # not at all -> 0

    def men(f: pd.DataFrame) -> None:
        f.loc[0, "smokes_bidis"] = 2.0  # some days -> 1
        f.loc[1, "smokes_bidis"] = 0.0  # not at all -> 0
        f.loc[2, "smokes_cigarettes"] = 2.0  # some days -> 1

    build(women, men)
    frame = cleaning.read_model_frame(settings).set_index("record_id")
    assert frame.loc["SYNTH-women-0000", "smokes_bidis"] == 1.0
    assert frame.loc["SYNTH-women-0001", "smokes_bidis"] == 0.0
    assert frame.loc["SYNTH-men-0000", "smokes_bidis"] == 1.0
    assert frame.loc["SYNTH-men-0001", "smokes_bidis"] == 0.0
    assert frame.loc["SYNTH-men-0002", "smokes_tobacco"] == 1.0
    assert set(frame["smokes_bidis"].dropna().unique()) <= {0.0, 1.0}


# --- derived features and links -----------------------------------------------------------


def test_mean_bp_uses_readings_two_and_three_when_both_valid() -> None:
    frame = pd.DataFrame(
        {
            "systolic_bp_1": [150.0, 150.0, np.nan],
            "systolic_bp_2": [120.0, np.nan, np.nan],
            "systolic_bp_3": [130.0, 140.0, np.nan],
        }
    )
    assert harmonization.mean_bp(frame, "systolic").tolist()[:2] == [125.0, 145.0]
    assert pd.isna(harmonization.mean_bp(frame, "systolic").iloc[2])


def test_any_yes_is_missing_only_when_nothing_is_known() -> None:
    frame = pd.DataFrame({"a": [1.0, 0.0, np.nan, 0.0], "b": [np.nan, 0.0, np.nan, np.nan]})
    assert harmonization.any_yes(frame, ("a", "b")).tolist()[:2] == [1.0, 0.0]
    out = harmonization.any_yes(frame, ("a", "b"))
    assert pd.isna(out.iloc[2]) and out.iloc[3] == 0.0


def test_model_features_come_out_in_schema_order(
    build: Callable[..., Any], settings: Settings, schema: FeatureSchema
) -> None:
    m = build()
    frame = cleaning.read_model_frame(settings)
    assert list(m.model_features) == [f.name for f in schema.model_features]
    assert set(frame["sex"]) == {"female", "male"}
    validation.validate(frame[list(m.model_features)], validation.model_frame_schema(schema))


def test_men_bmi_is_missing_until_the_household_file_is_linked(
    build: Callable[..., Any], settings: Settings
) -> None:
    m = build()
    assert m.links[0].status == "not_available"
    frame = cleaning.read_model_frame(settings)
    assert frame.loc[frame["respondent_file"] == "men", "bmi"].isna().all()


def test_household_file_fills_men_height_weight_and_bmi(
    build: Callable[..., Any], settings: Settings
) -> None:
    m = build(household=True)
    link = m.links[0]
    assert (link.status, link.rows_in_target, link.rows_matched) == ("linked", N, N - 3)
    frame = cleaning.read_model_frame(settings).set_index("record_id")
    assert frame.loc["SYNTH-men-0001", "bmi"] == pytest.approx(24.22)
    assert frame.loc["SYNTH-men-0001", "height_cm"] == pytest.approx(170.0)
    assert pd.isna(frame.loc["SYNTH-men-0000", "bmi"])  # flagged in the household file
    assert pd.isna(frame.loc[f"SYNTH-men-{N - 1:04d}", "bmi"])  # no roster line
    assert _counts(m, "bmi", "flagged", "men") == 1  # only interviewed men are counted
    assert _counts(m, "weight_kg", "unlinked", "men") == 3
    assert frame.loc[frame["respondent_file"] == "women", "bmi"].notna().all()


# --- leakage audit and report -------------------------------------------------------------


def test_leakage_audit_passes_l1_l2_and_flags_a_planted_proxy(
    build: Callable[..., Any], settings: Settings, schema: FeatureSchema
) -> None:
    build()
    frame = cleaning.read_model_frame(settings)
    audit = leakage_audit.run_audit(schema, frame)
    status = {c.id: c.status for c in audit.checks}
    assert status["L1"] == status["L2"] == "pass"
    assert status["L4"] == status["L7"] == "pending"
    planted = frame.copy()
    planted["random_glucose"] = planted["heart_disease_current"] * 300 + 80  # a copy of the target
    flagged = leakage_audit.run_audit(schema, planted)
    assert {c.id: c.status for c in flagged.checks}["L3"] == "warn"
    assert "random_glucose" in next(c.detail for c in flagged.checks if c.id == "L3")


def test_an_off_limits_column_cannot_become_a_feature(schema: FeatureSchema) -> None:
    data = schema.model_dump()
    data["model_features"] = (*data["model_features"], {"name": "told_high_bp", "kind": "binary"})
    for field in data["fields"]:
        if field["name"] == "told_high_bp":
            field["role"] = "design"
    with pytest.raises(ValueError, match="cannot be a model feature"):
        FeatureSchema.model_validate(data)


def test_report_validates_and_reconciles(
    build: Callable[..., Any],
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[1, "heart_disease_current"] = 8.0

    m = build(women)
    report = build_report(settings, sources, schema)
    path = settings.reports_dir / "data_quality" / "data_quality.json"
    loaded = DataQualityReport.model_validate_json(path.read_text())
    assert loaded.usable_labelled_records == m.retained_rows == 2 * N - 1
    final = loaded.counts[-1]
    assert (final.women, final.men, final.total) == (N - 1, N, 2 * N - 1)
    assert loaded.counts[0].total - sum(m.exclusions.values()) == final.total
    assert {t.group for t in loaded.target} == {"all", "women", "men"}
    assert any("nfhs5_household_pr not registered" in w for w in report.warnings)
    assert (settings.reports_dir / "data_quality" / "leakage_audit.json").is_file()
    md = (settings.reports_dir / "data_quality" / "data_quality.md").read_text()
    assert "Usable labelled records" in md and "L7" in md


def test_report_holds_no_individual_values(
    build: Callable[..., Any],
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
) -> None:
    def women(f: pd.DataFrame) -> None:
        f.loc[0, "random_glucose"] = 437.0  # a distinctive single value

    build(women)
    build_report(settings, sources, schema)
    text = (settings.reports_dir / "data_quality" / "data_quality.json").read_text()
    assert "SYNTH-women" not in text  # no record keys

    def numbers(node: Any) -> list[float]:
        if isinstance(node, dict):
            return [n for v in node.values() for n in numbers(v)]
        if isinstance(node, list):
            return [n for v in node for n in numbers(v)]
        return [float(node)] if isinstance(node, int | float) and not isinstance(node, bool) else []

    assert 437.0 not in numbers(json.loads(text))  # no single respondent's value (no min/max)
