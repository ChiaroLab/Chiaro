# Developer TOML Config Design

## Goal

Give developers an optional `photoai.toml` for tuning knobs (and log level) without a
rebuild, while keeping in-code defaults so the app runs with no config file.

## Scope

**In (v1):**
- Optional TOML load via stdlib `tomllib` + Pydantic models in `src/photoai/config.py`
- Sections: `[logging]` (`level`), `[pipeline]` (`preview_long_edge`)
- Env: `PHOTOAI_CONFIG` (explicit file path), `PHOTOAI_LOG_LEVEL` (overrides log level)
- Wire into `setup_logging()` and pipeline preview downscale
- Commit `photoai.example.toml`; gitignore local `photoai.toml`
- Pytest coverage for defaults, overrides, precedence, and validation errors

**Out (v1):**
- YAML
- End-user Settings UI / keyring (Phase 6.4)
- Moving every magic number into TOML
- Analysis thresholds (add `[analysis]` later when Phase 2 needs them)
- New dependencies

## Audience

Developers only. Not a user-facing settings system.

## Architecture

```
photoai.example.toml          # committed sample
photoai.toml                  # local overrides (gitignored)
src/photoai/config.py         # models + load_config() / get_config()
src/photoai/app.py            # load once at startup, setup_logging
src/photoai/core/pipeline.py  # preview_long_edge from config
src/photoai/log.py            # accept resolved level
```

### Models (defaults in code)

```python
class LoggingConfig(BaseModel):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"


class PipelineConfig(BaseModel):
    preview_long_edge: int = 1600  # must be >= 1


class AppConfig(BaseModel):
    logging: LoggingConfig = LoggingConfig()
    pipeline: PipelineConfig = PipelineConfig()
```

Unknown TOML keys are rejected (Pydantic extra forbid). Invalid types/levels fail fast.

### Load order

1. Start from in-code defaults (`AppConfig()`).
2. If `PHOTOAI_CONFIG` is set → load that path (error if missing or invalid).
3. Else if `./photoai.toml` exists relative to process cwd → merge overrides.
4. Else → defaults only.
5. If `PHOTOAI_LOG_LEVEL` is set → override `logging.level` (must be a valid level name).

### Example TOML

```toml
[logging]
level = "INFO"   # DEBUG | INFO | WARNING | ERROR

[pipeline]
preview_long_edge = 1600
```

### Runtime access

- `load_config()` runs once in `main()` and stores the result for `get_config()`.
- Tests call `load_config()` with a controlled cwd/env (or a test helper that resets the singleton).
- Pipeline uses `get_config().pipeline.preview_long_edge` at render time (so a loaded
  config applies without reimport tricks).
- Single source of truth for the default: `PipelineConfig.preview_long_edge = 1600`.
  `photoai.example.toml` and tests use the same value. Remove the standalone
  `PREVIEW_LONG_EDGE` constant from `pipeline.py` (or re-export
  `AppConfig().pipeline.preview_long_edge` as a named default for tests).

## Error handling

| Case | Behavior |
|------|----------|
| No optional `photoai.toml` | Defaults; app runs |
| `PHOTOAI_CONFIG` set but file missing | Raise clear error |
| Invalid TOML syntax | Raise clear error |
| Unknown key / bad type / bad level | Raise validation error |
| Invalid `PHOTOAI_LOG_LEVEL` | Raise clear error |

## Testing

`tests/test_config.py`:

- Defaults with no file
- TOML overrides `preview_long_edge` and log level
- `PHOTOAI_LOG_LEVEL` beats TOML
- `PHOTOAI_CONFIG` beats cwd `photoai.toml`
- Invalid level / invalid TOML raises

## Growth path

Add sections later as needed (`[analysis]` thresholds, debounce ms for UI, etc.).
Do not invent a large schema up front.
