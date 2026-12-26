# Save/load edits (roadmap 1.9) — design

## Intent
Persist each photo's recipe next to the file as `photo.jpg.photoai.json`, so reopening a photo restores its edits (non-destructive, Lightroom-like).

## Goals / non-goals
- Goals: explicit save (`Ctrl+S`), auto-load of an existing sidecar on open, safe handling of bad files.
- Non-goals: autosave, dirty indicator, unsaved-changes prompt on close, "edit file" abstraction. Autosave may come later.
- Anti-goal: never silently overwrite or discard a corrupt sidecar.

## Approaches
- **A (chosen):** pure `core/sidecar.py` + thin session/UI hook. Testable without Qt, matches the `core/` / `ui/` split.
- B: file I/O inside `EditorSession`. Mixes I/O into the Qt object; harder to test. Rejected.
- C: edit-file abstraction with dirty tracking. Over-built for explicit save. Rejected.

## Design
- `core/sidecar.py`
  - `sidecar_path(image_path)` -> `<name>.<ext>.photoai.json`.
  - `save_recipe(image_path, recipe)` writes `{"version": 1, "recipe": ...}` via temp file + atomic rename.
  - `load_recipe(image_path) -> Recipe | None`: `None` if absent; otherwise validated with `validate_recipe`.
  - `SidecarError(PhotoAIError)` for invalid JSON, unknown version, unknown ops/params.
- `EditorSession.set_recipe(recipe)`: replace recipe, emit `recipe_changed`, schedule render, reset undo history.
- `MainWindow`: "Save edits" action (`Ctrl+S`, enabled once a photo is loaded) writes the sidecar and toasts. `set_image` auto-loads the sidecar; on `SidecarError` it shows an error and starts from a fresh recipe, leaving the file untouched. Crop-preset selector is re-synced after load (as undo/redo do).

## Tests (first)
Round-trip, missing file, corrupt JSON, bad version, unknown op, clamping, atomic write; session `set_recipe`; UI: save then reopen restores sliders.

## Left to the builder
Exact toast wording; confirm `Ctrl+S` is unused.
