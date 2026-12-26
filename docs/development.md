# Development guide

Setup and conventions for working on Chiaro.

## Prerequisites

- Python 3.15+
- [uv](https://docs.astral.sh/uv/)
- A display for running the app and UI tests (`pytest-qt`)

## Setup

From the repository root:

```bash
uv sync --group dev
```

Optional: enable git hooks from [`.pre-commit-config.yaml`](../.pre-commit-config.yaml):

```bash
uv run pre-commit install
```

## Commands

| Task           | Command                                              |
| -------------- | ---------------------------------------------------- |
| Run the app    | `uv run photoai`                                     |
| Tests          | `uv run pytest -q`                                   |
| Lint + format  | `uv run ruff check --fix . && uv run ruff format .` |
| Type check     | `uv run ty check`                                    |

Agent-facing project brief: [AGENTS.md](../AGENTS.md). Longer product roadmap:
[ROADMAP.md](ROADMAP.md).

## Branching and CI

Integration branch is `develop`. Release branch is `main`.

1. Open feature work from `develop` and merge via PR into `develop`. CI runs on that PR.
2. When releasing, open a PR from `develop` into `main`. CI runs again on that PR.
3. After merge, tag the release as `vX.Y.Z` (CI also runs on `v*` tags).

GitHub branch protection on `main` (Settings → Branches / Rulesets):

- Require a pull request before merging
- Require the CI status check (`check`) to pass
- Prefer merging only from `develop` (restrict direct pushes to `main`)

Run lint/tests locally before merging into `develop` (`uv run ruff check --fix . && uv run ruff format .`, `uv run ty check`, `uv run pytest -q`).

## Architecture

Dependency direction is **ui → ai/analysis → core**. `core/` must not import Qt.

| Package     | Role                                              |
| ----------- | ------------------------------------------------- |
| `core/`     | Image I/O, ops, Recipe model, registry            |
| `analysis/` | Deterministic metrics → Diagnosis                 |
| `ai/`       | Local AI detection + advisor (placeholder)        |
| `ui/`       | Qt widgets; heavy work in `ui/workers.py`         |

Images are float32 NumPy arrays, RGB, range `[0, 1]`, shape `(H, W, 3)`. Between ops, values
can exceed 1 so that later ops can recover them; `Renderer` clips the result.

Every op is a pure function `op(img, **params) -> img`, registered in
`core/registry.py` with param min/max/default/step.

## What’s implemented

**Shipped in the UI**

- Open / Export for JPEG, PNG, TIFF (`core/image_io.py`, `ui/main_window.py`)
- Canvas preview with zoom/pan/before-after (`ui/canvas.py`)
- Background I/O and preview render via `QThreadPool` (`ui/workers.py`)

- Adjust panel with histogram and crop presets (`ui/panels/`, `ui/crop_presets.py`)
- Undo and redo (`core/history.py`, `ui/editor_session.py`)
- Saved edits next to the photo (`core/sidecar.py`)

**In core**

- `Recipe` / `Step` / `Param` (`core/recipe.py`)
- Op registry (`core/registry.py`)
- `Renderer` for previews and full-size exports (`core/pipeline.py`)
- Builtin ops: `exposure`, `contrast`, `highlights`, `shadows`, `white_balance`,
  `saturation`, `vibrance`, `sharpen`, `rotate`, `crop`

**In analysis** (not used by the UI yet)

- `compute_metrics`: brightness, clipping, contrast, color, sharpness, noise and tilt of a
  preview-sized image (`analysis/metrics.py`)
- `diagnose`: problems with suggested steps; its limits are in `THRESHOLDS`
  (`analysis/diagnose.py`)

**Placeholders**

- The `ai/` package exists but is empty
- The AI checklist panel (`ui/panels/ai_checklist.py`) is built but hidden, because
  photo analysis is not connected to the UI yet

## Adding an op

1. Create `src/photoai/core/ops/<name>.py` with a pure function, a `Param` tuple,
   and a `register()` that calls `register_op(...)`. See
   [`exposure.py`](../src/photoai/core/ops/exposure.py) as a template.
2. Clip values below 0, but keep values above 1. Do not mutate the input array (return a copy or a new
   array). Default params must be a no-op: the renderer skips such steps. If each output
   pixel depends only on the same input pixel, register the op with `per_pixel=True`, so
   that full-size renders can run it in strips.
3. Import and list the op in [`ops/__init__.py`](../src/photoai/core/ops/__init__.py)
   (`_BUILTIN_OPS` and exports). Importing the package registers builtins.
4. Add a pytest under `tests/core/ops/` using fixtures in `tests/fixtures/images`
   and helpers in `tests/core/ops/helpers.py` (assert default is a no-op; one
   directional behavior check).
5. Ask before adding a new third-party dependency.

## UI notes

- Keep business logic out of widgets; use signals/slots.
- Long-running work (load, save, future render/analyze) goes through workers on
  `QThreadPool`, not the UI thread.
- See `.cursor/rules/` for scoped agent rules (`core`, `ui`, `ai`).

## Conventions

- Never mutate the original image buffer.
- Never block the UI thread.
- Ask before adding a dependency.
- Prefer small, focused diffs; match existing style in neighboring files.
