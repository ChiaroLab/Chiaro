# Chiaro
Desktop photo editor built in Python. An AI advisor diagnoses a photo and proposes an
editable recipe of non-destructive fixes.

## Commands
- Run: `uv run photoai`
- Test: `uv run pytest -q`
- Lint/format: `uv run ruff check --fix . && uv run ruff format .`
- Types: `uv run ty check`

## Architecture (dependency direction: ui -> ai/analysis -> core)
- `core/`: image I/O, ops, Recipe model, pipeline. NO Qt imports.
- `analysis/`: deterministic metrics -> Diagnosis.
- `ai/`: VisionProvider protocol + providers; advisor builds a Recipe.
- `ui/`: Qt widgets only; heavy work runs in `ui/workers.py`.

## Conventions
- Images are float32 NumPy arrays, RGB, range [0, 1], shape (H, W, 3).
- Every op is a pure function `op(img, **params) -> img`, registered in `core/registry.py` with param min/max/default.
- Never mutate the original image. Never block the UI thread.
- Every new op or metric gets a pytest using `tests/fixtures/images`.
- Ask before adding a dependency.