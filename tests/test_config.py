"""Tests for developer TOML / env config loading."""

from pathlib import Path

import pytest

from photoai.config import (
    DEFAULT_PREVIEW_LONG_EDGE,
    AppConfig,
    ConfigError,
    get_config,
    load_config,
    reset_config,
)


@pytest.fixture(autouse=True)
def _reset() -> None:
    reset_config()
    yield
    reset_config()


def test_defaults_with_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PHOTOAI_CONFIG", raising=False)
    monkeypatch.delenv("PHOTOAI_LOG_LEVEL", raising=False)
    monkeypatch.chdir(tmp_path)

    cfg = load_config(cwd=tmp_path, environ={})
    assert cfg.logging.level == "INFO"
    assert cfg.pipeline.preview_long_edge == DEFAULT_PREVIEW_LONG_EDGE
    assert cfg.pipeline.preview_long_edge == 1600


def test_toml_overrides(tmp_path: Path) -> None:
    (tmp_path / "photoai.toml").write_text(
        '[logging]\nlevel = "DEBUG"\n\n[pipeline]\npreview_long_edge = 800\n',
        encoding="utf-8",
    )
    cfg = load_config(cwd=tmp_path, environ={})
    assert cfg.logging.level == "DEBUG"
    assert cfg.pipeline.preview_long_edge == 800


def test_photoai_log_level_beats_toml(tmp_path: Path) -> None:
    (tmp_path / "photoai.toml").write_text(
        '[logging]\nlevel = "DEBUG"\n',
        encoding="utf-8",
    )
    cfg = load_config(
        cwd=tmp_path,
        environ={"PHOTOAI_LOG_LEVEL": "WARNING"},
    )
    assert cfg.logging.level == "WARNING"


def test_photoai_config_beats_cwd_toml(tmp_path: Path) -> None:
    (tmp_path / "photoai.toml").write_text(
        "[pipeline]\npreview_long_edge = 800\n",
        encoding="utf-8",
    )
    other = tmp_path / "other.toml"
    other.write_text("[pipeline]\npreview_long_edge = 400\n", encoding="utf-8")
    cfg = load_config(
        cwd=tmp_path,
        environ={"PHOTOAI_CONFIG": str(other)},
    )
    assert cfg.pipeline.preview_long_edge == 400


def test_missing_photoai_config_raises(tmp_path: Path) -> None:
    missing = tmp_path / "missing.toml"
    with pytest.raises(ConfigError, match="missing file"):
        load_config(cwd=tmp_path, environ={"PHOTOAI_CONFIG": str(missing)})


def test_invalid_log_level_env_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="PHOTOAI_LOG_LEVEL"):
        load_config(cwd=tmp_path, environ={"PHOTOAI_LOG_LEVEL": "VERBOSE"})


def test_invalid_toml_raises(tmp_path: Path) -> None:
    (tmp_path / "photoai.toml").write_text("[[[not valid", encoding="utf-8")
    with pytest.raises(ConfigError, match="Invalid TOML"):
        load_config(cwd=tmp_path, environ={})


def test_unknown_key_raises(tmp_path: Path) -> None:
    (tmp_path / "photoai.toml").write_text(
        "[pipeline]\npreview_long_edge = 800\nextra = 1\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_config(cwd=tmp_path, environ={})


def test_invalid_value_names_the_file_and_setting(tmp_path: Path) -> None:
    path = tmp_path / "photoai.toml"
    path.write_text("[pipeline]\npreview_long_edge = 0\n", encoding="utf-8")

    with pytest.raises(ConfigError) as error:
        load_config(cwd=tmp_path, environ={})

    message = str(error.value)
    assert str(path) in message
    assert "pipeline.preview_long_edge" in message
    assert "errors.pydantic.dev" not in message


def test_file_that_is_not_utf8_raises(tmp_path: Path) -> None:
    (tmp_path / "photoai.toml").write_text("[pipeline]\n", encoding="utf-16")

    with pytest.raises(ConfigError, match="Invalid TOML"):
        load_config(cwd=tmp_path, environ={})


def test_get_config_defaults_before_load() -> None:
    assert get_config() == AppConfig()


def test_load_config_stores_for_get_config(tmp_path: Path) -> None:
    (tmp_path / "photoai.toml").write_text(
        "[pipeline]\npreview_long_edge = 512\n",
        encoding="utf-8",
    )
    load_config(cwd=tmp_path, environ={})
    assert get_config().pipeline.preview_long_edge == 512
