"""Contracts for ``configs/dataset_sources.yaml`` and ``configs/feature_schema.yaml``.

Both files drive ingestion: which raw files exist, how they are recognised, and
which variables are extracted from each. Adding a survey (e.g. NFHS-6, D-34) is a
config change validated here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.config.settings import Settings, load_yaml_config

DATASET_SOURCES_FILE = Path("configs") / "dataset_sources.yaml"
FEATURE_SCHEMA_FILE = Path("configs") / "feature_schema.yaml"

_ID_PATTERN = r"^[a-z][a-z0-9_]*$"
_VARIABLE_PATTERN = r"^[A-Za-z_][A-Za-z0-9_]*$"
_SHA256_PATTERN = r"^[0-9a-f]{64}$"


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class IngestionLimits(_StrictModel):
    """Resource limits applied while unpacking and reading raw files."""

    chunk_rows: int = Field(gt=0)
    max_uncompressed_bytes: int = Field(gt=0)
    min_free_disk_bytes: int = Field(ge=0)


class DatasetSource(_StrictModel):
    """One raw survey file as distributed by its publisher."""

    id: str = Field(pattern=_ID_PATTERN)
    dataset: str = Field(pattern=_ID_PATTERN)
    respondent_file: str = Field(pattern=_ID_PATTERN)
    name: str
    publisher: str
    landing_page: str = Field(pattern=r"^https://")
    data_year: str
    format: Literal["stata"]
    member_pattern: str = Field(min_length=1)
    expected_records: int = Field(gt=0)
    expected_records_source: str
    sha256: str | None = Field(default=None, pattern=_SHA256_PATTERN)
    count_mismatch_note: str | None = None
    terms: str | None = None
    # Who the survey interviewed (respondent files only); used by the model's support check.
    sex: Literal["female", "male"] | None = None
    eligible_age: tuple[float, float] | None = None

    @property
    def extract_stem(self) -> str:
        """File stem of the interim extract, e.g. ``nfhs5_women_extract``."""
        return f"{self.dataset}_{self.respondent_file}_extract"


class DatasetSourcesConfig(_StrictModel):
    """Contents of ``configs/dataset_sources.yaml``."""

    schema_version: Literal[1]
    ingestion: IngestionLimits
    sources: tuple[DatasetSource, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_ids(self) -> DatasetSourcesConfig:
        ids = [source.id for source in self.sources]
        stems = [source.extract_stem for source in self.sources]
        if len(set(ids)) != len(ids):
            raise ValueError("source ids must be unique")
        if len(set(stems)) != len(stems):
            raise ValueError("dataset + respondent_file must be unique per source")
        return self

    def age_support_by_sex(self) -> dict[str, tuple[float, float]]:
        """Widest interviewed age range per sex across all respondent sources."""
        ranges: dict[str, tuple[float, float]] = {}
        for source in self.sources:
            if source.sex is None or source.eligible_age is None:
                continue
            low, high = source.eligible_age
            if source.sex in ranges:
                low, high = min(low, ranges[source.sex][0]), max(high, ranges[source.sex][1])
            ranges[source.sex] = (low, high)
        return ranges

    def get(self, source_id: str) -> DatasetSource:
        """Return the source with ``source_id``.

        Raises:
            KeyError: if no such source is configured.
        """
        for source in self.sources:
            if source.id == source_id:
                return source
        raise KeyError(source_id)


class VariableMapping(_StrictModel):
    """Where a schema field lives in one source file."""

    variable: str = Field(pattern=_VARIABLE_PATTERN)
    label: str
    verified: bool = True


Role = Literal["key", "design", "analysis", "candidate", "feature"]
Kind = Literal["numeric", "binary", "category"]


class FieldCleaning(_StrictModel):
    """How one raw variable becomes a clean canonical value (docs/04 §8)."""

    kind: Kind
    missing_codes: dict[int, str] = Field(default_factory=dict)
    """Documented non-answer codes -> reason; set to missing and counted."""
    scale: float = Field(default=1.0, gt=0)
    valid_range: tuple[float, float] | None = None
    """Possible values after scaling; anything outside becomes missing ("implausible")."""
    top_code: float | None = None
    recode: dict[str, dict[int, float]] = Field(default_factory=dict)
    """Per source: raw code -> canonical value (harmonizes the women's and men's files)."""
    categories: dict[int, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _consistent(self) -> FieldCleaning:
        if self.valid_range is not None and self.valid_range[0] >= self.valid_range[1]:
            raise ValueError("valid_range must be (low, high) with low < high")
        if self.kind == "category" and not self.categories:
            raise ValueError("a category field needs categories")
        if self.kind != "numeric" and (self.valid_range or self.top_code or self.scale != 1.0):
            raise ValueError("scale, valid_range and top_code apply to numeric fields only")
        return self

    def allowed_raw_codes(self, source_id: str) -> set[float] | None:
        """Raw codes a source may contain (None for numeric fields: checked by range instead)."""
        if self.kind == "numeric":
            return None
        codes = self.recode.get(source_id) or (
            self.categories if self.kind == "category" else {0: 0.0, 1: 1.0}
        )
        return {float(code) for code in codes} | {float(code) for code in self.missing_codes}


class SchemaField(_StrictModel):
    """A raw variable extracted from each source, under one canonical name."""

    name: str = Field(pattern=_ID_PATTERN)
    role: Role
    note: str | None = None
    cleaning: FieldCleaning | None = None
    sources: dict[str, VariableMapping | None]


class TargetSpec(_StrictModel):
    """The outcome item; extracted under ``name``."""

    name: str = Field(pattern=_ID_PATTERN)
    sources: dict[str, VariableMapping]
    positive: int = 1
    negative: int = 0
    exclude_codes: dict[int, str] = Field(default_factory=dict)
    """Answer codes that make a row unusable (e.g. "don't know") -> exclusion reason."""


class Link(_StrictModel):
    """Fields filled into one respondent file from another file, matched on ``match_on``."""

    source: str = Field(pattern=_ID_PATTERN)
    into: str = Field(pattern=_ID_PATTERN)
    match_on: tuple[str, ...] = Field(min_length=1)
    fields: tuple[str, ...] = Field(min_length=1)


class DerivedFeature(_StrictModel):
    """A feature computed from cleaned fields (implemented in ``heartguard.data.harmonization``)."""

    name: str = Field(pattern=_ID_PATTERN)
    description: str = Field(min_length=10)


class ModelFeature(_StrictModel):
    """One model input, in model order."""

    name: str = Field(pattern=_ID_PATTERN)
    kind: Kind


class Exclusion(_StrictModel):
    """Variables that must never be extracted, with the reason."""

    reason: str = Field(min_length=10)
    variables: dict[str, tuple[str, ...]]


class FeatureSchema(_StrictModel):
    """Contents of ``configs/feature_schema.yaml``."""

    schema_version: int = Field(ge=0)
    status: Literal["draft", "approved"]
    dictionary_source: str
    dictionary_checked: str
    target: TargetSpec
    fields: tuple[SchemaField, ...] = Field(min_length=1)
    links: tuple[Link, ...] = ()
    derived: tuple[DerivedFeature, ...] = ()
    model_features: tuple[ModelFeature, ...] = ()
    acknowledged_exclusions: dict[str, str] = Field(default_factory=dict)
    """Row-exclusion reason -> why removing more than 5% of rows is acceptable (AC-DQ-04)."""
    excluded: tuple[Exclusion, ...] = ()

    @model_validator(mode="after")
    def _consistent(self) -> FeatureSchema:
        names = [field.name for field in self.fields] + [self.target.name]
        if len(set(names)) != len(names):
            raise ValueError("field names (including the target) must be unique")
        if sum(field.role == "key" for field in self.fields) != 1:
            raise ValueError("exactly one field must have role 'key'")
        for source_id, target in self.target.sources.items():
            mapped = [target.variable] + [
                mapping.variable
                for field in self.fields
                if (mapping := field.sources.get(source_id)) is not None
            ]
            if len(set(mapped)) != len(mapped):
                raise ValueError(f"a variable is mapped twice for source {source_id}")
            leaked = set(mapped) & set(self.excluded_for(source_id))
            if leaked:
                raise ValueError(f"excluded variables are mapped for source {source_id}")
        by_name = {field.name: field for field in self.fields}
        for link in self.links:
            for name in (*link.match_on, *link.fields):
                field = by_name.get(name)
                if field is None or field.sources.get(link.source) is None:
                    raise ValueError(f"link field {name} is not mapped for {link.source}")
            for name in link.match_on:
                if by_name[name].sources.get(link.into) is None:
                    raise ValueError(f"link key {name} is not mapped for {link.into}")
        derived = {feature.name for feature in self.derived}
        if derived & set(by_name):
            raise ValueError("derived feature names must not repeat field names")
        model = [feature.name for feature in self.model_features]
        if len(set(model)) != len(model):
            raise ValueError("model_features must be unique")
        unknown = set(model) - set(by_name) - derived
        if unknown:
            raise ValueError(f"model_features not defined as a field or derived: {sorted(unknown)}")
        for name in model:
            field = by_name.get(name)
            if field is not None and field.role not in ("candidate", "feature"):
                raise ValueError(f"{name} has role {field.role} and cannot be a model feature")
        for field in self.fields:
            if field.role == "feature" and field.name not in model:
                raise ValueError(f"{field.name} has role 'feature' but is not in model_features")
            if field.cleaning is not None:
                for source_id in field.cleaning.recode:
                    if field.sources.get(source_id) is None:
                        raise ValueError(f"{field.name}: recode for unmapped source {source_id}")
        return self

    def field(self, name: str) -> SchemaField:
        """The field called ``name``."""
        return next(field for field in self.fields if field.name == name)

    def fields_for(self, source_id: str) -> tuple[SchemaField, ...]:
        """Fields mapped for a source, in schema order."""
        return tuple(field for field in self.fields if field.sources.get(source_id) is not None)

    def link_for(self, source_id: str) -> Link | None:
        """The link that reads from ``source_id``, if that source is a linked file."""
        return next((link for link in self.links if link.source == source_id), None)

    def columns_for(self, source_id: str) -> dict[str, str]:
        """Map raw variable name -> canonical name for everything extracted from a source.

        The target comes last. Fields without a mapping for this source are skipped.
        """
        columns: dict[str, str] = {}
        for field in self.fields:
            mapping = field.sources.get(source_id)
            if mapping is not None:
                columns[mapping.variable] = field.name
        target = self.target.sources.get(source_id)
        if target is not None:
            columns[target.variable] = self.target.name
        return columns

    def excluded_for(self, source_id: str) -> tuple[str, ...]:
        """All variables excluded for a source."""
        return tuple(
            variable
            for exclusion in self.excluded
            for variable in exclusion.variables.get(source_id, ())
        )

    @property
    def key_field(self) -> str:
        return next(field.name for field in self.fields if field.role == "key")


def load_dataset_sources(settings: Settings) -> DatasetSourcesConfig:
    """Load and validate ``configs/dataset_sources.yaml``."""
    return load_yaml_config(settings.project_root / DATASET_SOURCES_FILE, DatasetSourcesConfig)


def load_feature_schema(settings: Settings) -> FeatureSchema:
    """Load and validate ``configs/feature_schema.yaml``."""
    return load_yaml_config(settings.project_root / FEATURE_SCHEMA_FILE, FeatureSchema)
