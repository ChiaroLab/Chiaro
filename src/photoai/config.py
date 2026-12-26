"""Developer-facing app config (optional TOML + env overrides)."""

import os
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field, ValidationError

LogLevelName = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

_VALID_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR"})

_CONFIG_ENV = "PHOTOAI_CONFIG"
_LOG_LEVEL_ENV = "PHOTOAI_LOG_LEVEL"
_DEFAULT_TOML_NAME = "photoai.toml"


class LoggingConfig(BaseModel):
    """Logging knobs."""

    model_config = ConfigDict(extra="forbid")

    level: LogLevelName = "INFO"


class PipelineConfig(BaseModel):
    """Pipeline tunables."""

    model_config = ConfigDict(extra="forbid")

    preview_long_edge: int = Field(default=1600, ge=1)


class AppConfig(BaseModel):
    """Root developer config."""

    model_config = ConfigDict(extra="forbid")

    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    pipeline: PipelineConfig = Field(default_factory=PipelineConfig)


DEFAULT_PREVIEW_LONG_EDGE = PipelineConfig().preview_long_edge


class _ConfigState:
    current: AppConfig | None = None


_state = _ConfigState()


class ConfigError(Exception):
    """Invalid or missing developer configuration."""


def reset_config() -> None:
    """Clear the process-wide config (for tests)."""
    _state.current = None


def get_config() -> AppConfig:
    """Return the loaded config, or defaults if ``load_config`` was never called."""
    if _state.current is None:
        return AppConfig()
    return _state.current


def load_config(
    *,
    cwd: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> AppConfig:
    """Load config from env/TOML, store process-wide, and return it.

    Precedence:
    1. In-code defaults
    2. ``PHOTOAI_CONFIG`` path if set, else ``./photoai.toml`` if present
    3. ``PHOTOAI_LOG_LEVEL`` overrides ``logging.level`` when set
    """
    env: Mapping[str, str] = environ if environ is not None else os.environ
    base = cwd if cwd is not None else Path.cwd()

    path = _config_path(env, base)
    cfg = _read_config(path) if path is not None else AppConfig()
    cfg = _with_log_level_override(cfg, env)
    _state.current = cfg
    return cfg


def _config_path(env: Mapping[str, str], base: Path) -> Path | None:
    config_path_env = env.get(_CONFIG_ENV)
    if config_path_env:
        path = Path(config_path_env).expanduser()
        if not path.is_file():
            msg = f"{_CONFIG_ENV} points to missing file: {path}"
            raise ConfigError(msg)
        return path
    default_path = base / _DEFAULT_TOML_NAME
    return default_path if default_path.is_file() else None


def _read_config(path: Path) -> AppConfig:
    try:
        return AppConfig.model_validate(_read_toml(path))
    except ValidationError as exc:
        problems = [
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        ]
        msg = "\n".join([f"Invalid settings in {path}:", *problems])
        raise ConfigError(msg) from exc


def _with_log_level_override(cfg: AppConfig, env: Mapping[str, str]) -> AppConfig:
    log_level_env = env.get(_LOG_LEVEL_ENV)
    if log_level_env is None:
        return cfg
    level = log_level_env.strip().upper()
    if level not in _VALID_LOG_LEVELS:
        allowed = ", ".join(sorted(_VALID_LOG_LEVELS))
        msg = f"Invalid {_LOG_LEVEL_ENV}={log_level_env!r}; expected one of: {allowed}"
        raise ConfigError(msg)
    return cfg.model_copy(update={"logging": LoggingConfig(level=cast(LogLevelName, level))})


def _read_toml(path: Path) -> dict[str, object]:
    try:
        with path.open("rb") as fh:
            raw = tomllib.load(fh)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        msg = f"Invalid TOML in {path}: {exc}"
        raise ConfigError(msg) from exc
    except OSError as exc:
        msg = f"Could not read config {path}: {exc}"
        raise ConfigError(msg) from exc
    if not isinstance(raw, dict):
        msg = f"Config root must be a table: {path}"
        raise ConfigError(msg)
    return raw
