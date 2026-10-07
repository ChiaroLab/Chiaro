# Developer TOML Config Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Optional developer `photoai.toml` + env overrides for log level and preview long edge, with in-code defaults.

**Architecture:** Pydantic `AppConfig` loaded once via `load_config()` (tomllib); `get_config()` for runtime; `app.main` wires logging; pipeline reads `preview_long_edge` from config.

**Tech Stack:** Python 3.12, stdlib `tomllib`, existing Pydantic, pytest.

## Global Constraints

- No new dependencies.
- No `from __future__ import annotations` in new/edited app code for this task.
- Developers only; not user Settings.
- Unknown TOML keys forbidden; fail fast on invalid config/env.

---

### Task 1: Config module + tests

**Files:**
- Create: `src/photoai/config.py`
- Create: `tests/test_config.py`
- Create: `photoai.example.toml`
- Modify: `.gitignore` (add `photoai.toml`)

- [ ] **Step 1: Write failing tests** in `tests/test_config.py` for defaults, TOML override, env precedence, validation errors, with `reset_config()` for isolation.

- [ ] **Step 2: Implement** `LoggingConfig`, `PipelineConfig`, `AppConfig`, `load_config()`, `get_config()`, `reset_config()`.

- [ ] **Step 3: Add** `photoai.example.toml` and gitignore entry.

- [ ] **Step 4: Run** `uv run pytest tests/test_config.py -q` — expect PASS.

### Task 2: Wire app + pipeline

**Files:**
- Modify: `src/photoai/app.py`
- Modify: `src/photoai/log.py` (accept str or int level if helpful)
- Modify: `src/photoai/core/pipeline.py`
- Modify: `tests/core/test_pipeline.py` (use config default for long edge)

- [ ] **Step 1: Wire** `main()` → `load_config()` → `setup_logging(level=...)`.

- [ ] **Step 2: Pipeline** `downscale_for_preview` uses `get_config().pipeline.preview_long_edge`; re-export default for tests as `DEFAULT_PREVIEW_LONG_EDGE = PipelineConfig().preview_long_edge` or `AppConfig().pipeline.preview_long_edge`.

- [ ] **Step 3: Run** full pytest, ruff, ty — expect green.
