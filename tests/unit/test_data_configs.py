from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from heartguard.config import load_settings
from heartguard.config.datasets import (
    DatasetSourcesConfig,
    FeatureSchema,
    load_dataset_sources,
    load_feature_schema,
)
from heartguard.errors import ConfigError

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[2]
WOMEN, MEN, HOUSEHOLD = "nfhs5_women_ir", "nfhs5_men_mr", "nfhs5_household_pr"


@pytest.fixture(scope="module")
def schema() -> FeatureSchema:
    return load_feature_schema(load_settings(REPO_ROOT, environ={}))


@pytest.fixture(scope="module")
def sources() -> DatasetSourcesConfig:
    return load_dataset_sources(load_settings(REPO_ROOT, environ={}))


def _raw(name: str) -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((REPO_ROOT / "configs" / name).read_text())
    return data


def test_every_schema_source_is_configured_and_vice_versa(
    schema: FeatureSchema, sources: DatasetSourcesConfig
) -> None:
    configured = {source.id for source in sources.sources}
    linked = {link.source for link in schema.links}
    respondents = configured - linked
    assert linked == {HOUSEHOLD}
    assert set(schema.target.sources) == respondents
    for field in schema.fields:
        assert respondents <= set(field.sources) <= configured, field.name


def test_target_is_the_currently_has_heart_disease_item(schema: FeatureSchema) -> None:
    assert schema.target.name == "heart_disease_current"
    assert schema.target.sources[WOMEN].variable == "s728e"
    assert schema.target.sources[MEN].variable == "sm627e"
    assert list(schema.columns_for(WOMEN).values())[-1] == "heart_disease_current"


def test_heart_disease_treatment_items_are_excluded_and_never_extracted(
    schema: FeatureSchema,
) -> None:
    assert "s728eb" in schema.excluded_for(WOMEN)
    assert "sm627eb" in schema.excluded_for(MEN)
    for source_id in (WOMEN, MEN):
        assert not set(schema.columns_for(source_id)) & set(schema.excluded_for(source_id))


def test_medication_items_are_excluded(schema: FeatureSchema) -> None:
    assert {"sb21", "sb57"} <= set(schema.excluded_for(WOMEN))
    assert {"smb21", "smb57"} <= set(schema.excluded_for(MEN))


def test_men_bmi_comes_from_the_household_file(schema: FeatureSchema) -> None:
    bmi = schema.field("bmi")
    assert bmi.sources[MEN] is None
    assert "bmi" not in schema.columns_for(MEN).values()
    link = schema.link_for(HOUSEHOLD)
    assert link is not None and link.into == MEN
    assert set(link.fields) == {"weight_kg", "height_cm", "bmi"}
    assert schema.columns_for(HOUSEHOLD)["hb40"] == "bmi"


def test_unverified_mappings_are_only_standard_dhs_names(schema: FeatureSchema) -> None:
    unverified = {
        mapping.variable
        for field in schema.fields
        for mapping in field.sources.values()
        if mapping is not None and not mapping.verified
    }
    assert unverified == {"hv001", "hv002", "hvidx", "hb2", "hb3", "hb40"}


def test_source_counts_match_public_dictionary(sources: DatasetSourcesConfig) -> None:
    assert sources.get(WOMEN).expected_records == 724115
    assert sources.get(MEN).expected_records == 101839
    assert sources.get(WOMEN).extract_stem == "nfhs5_women_extract"


def _validate_schema(edit: Any) -> None:
    data = _raw("feature_schema.yaml")
    edit(data)
    FeatureSchema.model_validate(data)


def test_schema_rejects_mapping_an_excluded_variable() -> None:
    def edit(d: dict[str, Any]) -> None:
        d["fields"][0]["sources"][WOMEN]["variable"] = "s728eb"

    with pytest.raises(ValueError, match="excluded variables are mapped"):
        _validate_schema(edit)


def test_schema_rejects_duplicate_field_names() -> None:
    with pytest.raises(ValueError, match="unique"):
        _validate_schema(lambda d: d["fields"].append(d["fields"][1]))


def test_schema_rejects_two_keys() -> None:
    def edit(d: dict[str, Any]) -> None:
        d["fields"][1]["role"] = "key"

    with pytest.raises(ValueError, match="exactly one field"):
        _validate_schema(edit)


def test_schema_rejects_same_variable_twice() -> None:
    def edit(d: dict[str, Any]) -> None:
        d["fields"][2]["sources"][WOMEN]["variable"] = "v001"

    with pytest.raises(ValueError, match="mapped twice"):
        _validate_schema(edit)


def test_sources_reject_duplicate_ids() -> None:
    data = _raw("dataset_sources.yaml")
    data["sources"].append(data["sources"][0])
    with pytest.raises(ValueError, match="unique"):
        DatasetSourcesConfig.model_validate(data)


def test_sources_reject_bad_pinned_checksum(project_root: Path) -> None:
    data = _raw("dataset_sources.yaml")
    data["sources"][0]["sha256"] = "not-a-hash"
    (project_root / "configs" / "dataset_sources.yaml").write_text(yaml.safe_dump(data))
    with pytest.raises(ConfigError, match=r"sources\.0\.sha256"):
        load_dataset_sources(load_settings(project_root, environ={}))


def test_model_features_are_defined_and_never_design_or_analysis(schema: FeatureSchema) -> None:
    names = [feature.name for feature in schema.model_features]
    assert names[:2] == ["sex", "age_years"]
    derived = {feature.name for feature in schema.derived}
    for name in names:
        if name not in derived:
            assert schema.field(name).role in ("candidate", "feature")
    assert not set(names) & {
        f.name for f in schema.fields if f.role in ("key", "design", "analysis")
    }


def test_women_and_men_codes_are_harmonized(schema: FeatureSchema) -> None:
    bidis = schema.field("smokes_bidis").cleaning
    assert bidis is not None
    assert bidis.recode[WOMEN] == {1: 1, 2: 1, 3: 0}  # every day, some days, not at all
    assert bidis.recode[MEN] == {0: 0, 1: 1, 2: 1}
    assert schema.field("uses_gutkha").sources[MEN] is not None


def test_dhs_special_codes_are_missing_not_values(schema: FeatureSchema) -> None:
    sbp = schema.field("systolic_bp_1").cleaning
    glucose = schema.field("random_glucose").cleaning
    assert sbp is not None and glucose is not None
    assert set(sbp.missing_codes) == {994, 995, 996}
    assert set(glucose.missing_codes) == {995, 996, 998}
    assert glucose.top_code == 499


def test_schema_rejects_unknown_model_feature() -> None:
    with pytest.raises(ValueError, match="model_features not defined"):
        _validate_schema(lambda d: d["model_features"].append({"name": "nope", "kind": "numeric"}))


def test_schema_rejects_design_field_as_model_feature() -> None:
    with pytest.raises(ValueError, match="cannot be a model feature"):
        _validate_schema(lambda d: d["model_features"].append({"name": "state", "kind": "numeric"}))


def test_schema_rejects_link_on_unmapped_field() -> None:
    def edit(d: dict[str, Any]) -> None:
        d["links"][0]["fields"].append("random_glucose")

    with pytest.raises(ValueError, match="link field random_glucose"):
        _validate_schema(edit)
