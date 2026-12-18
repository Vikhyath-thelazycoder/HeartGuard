"""Settings: YAML configuration files plus ``HEARTGUARD_*`` environment overrides.

All tunables live in ``configs/*.yaml`` and are validated into Pydantic models at
start-up. Environment variables override paths and the log level only (docs/12 §7).
Every failure raises :class:`~heartguard.errors.ConfigError` naming the file or
variable and the offending field, never the value.
"""

from __future__ import annotations

import os
import warnings
from collections.abc import Mapping
from pathlib import Path
from typing import Literal, TypeVar

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from heartguard.errors import ConfigError

ENV_PREFIX = "HEARTGUARD_"
LEGACY_ENV_PREFIX = "HEARTWISE_"  # pre-rename name (P17); still read, with a warning
APP_CONFIG_FILE = Path("configs") / "app_config.yaml"
ENV_FILE = Path(".env")
LOCAL_API_HOSTS = frozenset({"127.0.0.1", "localhost"})

ModelT = TypeVar("ModelT", bound=BaseModel)


class _StrictModel(BaseModel):
    """Base for config models: unknown keys are errors, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ApiConfig(_StrictModel):
    """Local HTTP API settings."""

    host: str
    port: int = Field(ge=1, le=65535)
    cors_allow_origins: tuple[str, ...]
    max_body_bytes: int = Field(gt=0)

    @field_validator("host")
    @classmethod
    def _host_is_local(cls, host: str) -> str:
        if host not in LOCAL_API_HOSTS:
            raise ValueError("API must bind to 127.0.0.1 or localhost in v1")
        return host


class LocaleConfig(_StrictModel):
    """Country-specific settings shown in the UI."""

    country: Literal["IN"]
    emergency_number: str = Field(pattern=r"^\d{3,4}$")
    units: Literal["metric"]


class DemoProfile(_StrictModel):
    """A fictional person for demonstrations; ``values`` follow the check-form contract."""

    name: str
    description: str
    values: dict[str, str | int | float | bool]


class AppConfig(_StrictModel):
    """Contents of ``configs/app_config.yaml``."""

    schema_version: Literal[1]
    api: ApiConfig
    locale: LocaleConfig
    demo_profiles: tuple[DemoProfile, ...] = ()


class RuntimeSettings(_StrictModel):
    """Values that ``HEARTGUARD_*`` environment variables may override."""

    env: Literal["development", "demo"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    artifact_dir: Path = Path("artifacts")
    data_dir: Path = Path("data")
    reports_dir: Path = Path("reports")


class Settings(_StrictModel):
    """The single settings object passed explicitly to components."""

    project_root: Path
    runtime: RuntimeSettings
    app: AppConfig

    def resolve(self, path: Path) -> Path:
        """Return ``path`` resolved against the project root."""
        return path if path.is_absolute() else self.project_root / path

    @property
    def artifact_dir(self) -> Path:
        return self.resolve(self.runtime.artifact_dir)

    @property
    def data_dir(self) -> Path:
        return self.resolve(self.runtime.data_dir)

    @property
    def reports_dir(self) -> Path:
        return self.resolve(self.runtime.reports_dir)

    @property
    def logs_dir(self) -> Path:
        return self.project_root / "logs"


def _describe(error: ValidationError) -> str:
    """Summarise validation errors by field location and rule, without input values."""
    lines = []
    for item in error.errors(include_input=False, include_url=False):
        location = ".".join(str(part) for part in item["loc"]) or "<root>"
        lines.append(f"  - {location}: {item['msg']}")
    return "\n".join(lines)


def load_yaml_config(path: Path, model: type[ModelT]) -> ModelT:
    """Load a YAML file and validate it into ``model``.

    Raises:
        ConfigError: if the file is missing, is not valid YAML, or fails validation.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigError(f"Config file not found: {path}") from None
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 1})" if mark is not None else ""
        raise ConfigError(f"Config file is not valid YAML: {path}{where}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"Config file must contain a mapping at the top level: {path}")
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(f"Invalid config in {path}:\n{_describe(exc)}") from None


def read_env_file(path: Path) -> dict[str, str]:
    """Parse a ``KEY=VALUE`` env file; ``#`` starts a comment. Missing file -> empty."""
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        key, sep, value = line.partition("=")
        if not sep or not key.strip():
            raise ConfigError(f"Malformed line {number} in {path}: expected KEY=VALUE")
        values[key.strip()] = value.strip().strip("\"'")
    return values


def _runtime_from_env(variables: Mapping[str, str], source: str) -> RuntimeSettings:
    allowed = RuntimeSettings.model_fields
    overrides: dict[str, str] = {}
    legacy = sorted(name for name in variables if name.startswith(LEGACY_ENV_PREFIX))
    if legacy:
        warnings.warn(
            f"{', '.join(legacy)} in {source}: rename to {ENV_PREFIX}*",
            UserWarning,
            stacklevel=3,
        )
    # Old names first so a new name for the same field wins.
    renamed = {
        ENV_PREFIX + name.removeprefix(LEGACY_ENV_PREFIX): variables[name] for name in legacy
    }
    for name, value in {**renamed, **variables}.items():
        if not name.startswith(ENV_PREFIX):
            continue
        field = name.removeprefix(ENV_PREFIX).lower()
        if field not in allowed:
            known = ", ".join(ENV_PREFIX + key.upper() for key in allowed)
            raise ConfigError(f"Unknown environment variable {name} in {source}; known: {known}")
        overrides[field] = value
    try:
        return RuntimeSettings.model_validate(overrides)
    except ValidationError as exc:
        raise ConfigError(f"Invalid HEARTGUARD_* variable in {source}:\n{_describe(exc)}") from None


def find_project_root(start: Path) -> Path:
    """Return the nearest ancestor of ``start`` containing ``configs/app_config.yaml``."""
    for candidate in (start, *start.parents):
        if (candidate / APP_CONFIG_FILE).is_file():
            return candidate
    raise ConfigError(f"No project root ({APP_CONFIG_FILE} not found) above {start}")


def load_settings(
    project_root: Path | None = None, environ: Mapping[str, str] | None = None
) -> Settings:
    """Load and validate all settings.

    Args:
        project_root: Repository root; found from the working directory when omitted.
        environ: Environment variables; ``os.environ`` when omitted. They take
            precedence over the project's ``.env`` file.

    Raises:
        ConfigError: if any file or variable is invalid.
    """
    root = (project_root or find_project_root(Path.cwd())).resolve()
    variables = {**read_env_file(root / ENV_FILE), **(os.environ if environ is None else environ)}
    return Settings(
        project_root=root,
        runtime=_runtime_from_env(variables, f"environment or {root / ENV_FILE}"),
        app=load_yaml_config(root / APP_CONFIG_FILE, AppConfig),
    )
