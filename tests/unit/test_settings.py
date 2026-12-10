from __future__ import annotations

from pathlib import Path

import pytest

from heartguard.config import AppConfig, find_project_root, load_settings, load_yaml_config
from heartguard.errors import ConfigError

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[2]


def _write_app_config(root: Path, text: str) -> None:
    (root / "configs" / "app_config.yaml").write_text(text, encoding="utf-8")


def test_repository_app_config_is_valid() -> None:
    settings = load_settings(REPO_ROOT, environ={})
    assert settings.app.api.host == "127.0.0.1"
    assert settings.app.locale.emergency_number == "112"


def test_defaults_resolve_paths_against_project_root(project_root: Path) -> None:
    settings = load_settings(project_root, environ={})
    assert settings.runtime.env == "development"
    assert settings.runtime.log_level == "INFO"
    assert settings.data_dir == project_root.resolve() / "data"
    assert settings.artifact_dir == project_root.resolve() / "artifacts"
    assert settings.logs_dir == project_root.resolve() / "logs"


def test_environment_overrides_paths_and_level(project_root: Path) -> None:
    settings = load_settings(
        project_root,
        environ={"HEARTGUARD_LOG_LEVEL": "DEBUG", "HEARTGUARD_DATA_DIR": "elsewhere/data"},
    )
    assert settings.runtime.log_level == "DEBUG"
    assert settings.data_dir == project_root.resolve() / "elsewhere" / "data"


def test_env_file_is_read_and_environment_wins(project_root: Path) -> None:
    (project_root / ".env").write_text(
        "# comment\nHEARTGUARD_ENV=demo   # inline comment\nHEARTGUARD_LOG_LEVEL=WARNING\n",
        encoding="utf-8",
    )
    settings = load_settings(project_root, environ={"HEARTGUARD_LOG_LEVEL": "ERROR"})
    assert settings.runtime.env == "demo"
    assert settings.runtime.log_level == "ERROR"


def test_env_example_is_valid() -> None:
    from heartguard.config.settings import read_env_file

    variables = read_env_file(REPO_ROOT / ".env.example")
    settings = load_settings(REPO_ROOT, environ=variables)
    assert settings.runtime.env == "development"


def test_unknown_heartguard_variable_fails_clearly(project_root: Path) -> None:
    with pytest.raises(ConfigError, match="HEARTGUARD_LOGLEVEL"):
        load_settings(project_root, environ={"HEARTGUARD_LOGLEVEL": "INFO"})


def test_invalid_log_level_names_field_not_value(project_root: Path) -> None:
    with pytest.raises(ConfigError, match="log_level") as excinfo:
        load_settings(project_root, environ={"HEARTGUARD_LOG_LEVEL": "LOUD-SECRET"})
    assert "LOUD-SECRET" not in str(excinfo.value)


def test_malformed_env_file_line_fails(project_root: Path) -> None:
    (project_root / ".env").write_text("HEARTGUARD_ENV\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="line 1"):
        load_settings(project_root, environ={})


def test_missing_config_file_fails_clearly(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_yaml_config(tmp_path / "missing.yaml", AppConfig)


def test_invalid_yaml_reports_line(project_root: Path) -> None:
    _write_app_config(project_root, "schema_version: 1\napi: [unclosed\n")
    with pytest.raises(ConfigError, match="not valid YAML"):
        load_settings(project_root, environ={})


def test_non_mapping_yaml_fails(project_root: Path) -> None:
    _write_app_config(project_root, "- just\n- a list\n")
    with pytest.raises(ConfigError, match="mapping"):
        load_settings(project_root, environ={})


def test_unknown_key_fails_with_location(project_root: Path) -> None:
    path = project_root / "configs" / "app_config.yaml"
    path.write_text(path.read_text() + "unexpected_key: 1\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="unexpected_key"):
        load_settings(project_root, environ={})


def test_public_api_host_is_rejected(project_root: Path) -> None:
    path = project_root / "configs" / "app_config.yaml"
    path.write_text(path.read_text().replace("127.0.0.1  ", "0.0.0.0  ", 1), encoding="utf-8")
    with pytest.raises(ConfigError, match=r"api\.host") as excinfo:
        load_settings(project_root, environ={})
    assert "0.0.0.0" not in str(excinfo.value)


def test_out_of_range_port_fails(project_root: Path) -> None:
    path = project_root / "configs" / "app_config.yaml"
    path.write_text(path.read_text().replace("port: 8000", "port: 70000"), encoding="utf-8")
    with pytest.raises(ConfigError, match=r"api\.port"):
        load_settings(project_root, environ={})


def test_find_project_root_walks_up(project_root: Path) -> None:
    nested = project_root / "a" / "b"
    nested.mkdir(parents=True)
    assert find_project_root(nested) == project_root


def test_find_project_root_fails_outside_project(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="No project root"):
        find_project_root(tmp_path)


def test_settings_are_immutable(project_root: Path) -> None:
    settings = load_settings(project_root, environ={})
    with pytest.raises(ValueError, match="frozen"):
        settings.runtime.log_level = "DEBUG"


def test_legacy_heartwise_variables_still_work_with_warning(project_root: Path) -> None:
    with pytest.warns(UserWarning, match="HEARTWISE_LOG_LEVEL"):
        settings = load_settings(
            project_root,
            environ={
                "HEARTWISE_LOG_LEVEL": "DEBUG",
                "HEARTWISE_ENV": "demo",
                "HEARTGUARD_ENV": "development",
            },
        )
    assert settings.runtime.log_level == "DEBUG"
    assert settings.runtime.env == "development"  # the new name wins
