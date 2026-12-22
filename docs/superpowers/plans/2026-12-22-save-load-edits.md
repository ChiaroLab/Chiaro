# Save/load edits Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Persist a photo's recipe to `photo.jpg.photoai.json` on explicit save and restore it on open.

**Architecture:** Pure `core/sidecar.py` does path, atomic write and validated read. `EditorSession.set_recipe` swaps the recipe. `MainWindow` adds a `Ctrl+S` "Save edits" action and loads the sidecar in `set_image`.

**Tech Stack:** Python, Pydantic, PySide6, pytest/pytest-qt.

**Spec:** `docs/superpowers/specs/2026-12-22-save-load-edits-design.md`

## Global Constraints

- Sidecar name: `<image file name>.photoai.json` (`photo.jpg` -> `photo.jpg.photoai.json`), next to the image.
- File content: `{"version": 1, "recipe": <Recipe>}`.
- Atomic write: temp file + rename. Bad sidecar is never overwritten or deleted on load.
- Errors: `SidecarError(PhotoAIError)` in `exceptions.py`; no bare `except`; use `logging`.
- Per user rules: do NOT `git commit` unless the user asks. Before done: `ruff check --fix && ruff format && ty check` and `pytest`.

## Review Focus

- Image path with no write permission / read-only folder: save shows an error, does not crash.
- Sidecar with valid JSON but wrong shape (`[]`, missing `recipe`): `SidecarError`, not `KeyError`/`ValidationError`.
- Out-of-range param in file: clamped, not rejected.
- Opening a photo with a bad sidecar: photo still opens, fresh recipe, file untouched.
- Opening photo B (no sidecar) after photo A (with sidecar): B must not inherit A's edits.

---

### Task 1: Sidecar module

**Files:**
- Modify: `src/photoai/exceptions.py`
- Create: `src/photoai/core/sidecar.py`
- Test: `tests/core/test_sidecar.py`

**Interfaces:**
- Produces: `SidecarError(PhotoAIError)`; `SIDECAR_VERSION: Final = 1`; `sidecar_path(image_path: Path) -> Path`; `save_recipe(image_path: Path, recipe: Recipe) -> Path`; `load_recipe(image_path: Path) -> Recipe | None`. `load_recipe` calls `ensure_ops_registered()` then `validate_recipe`.

- [ ] **Step 1: Write failing tests** in `tests/core/test_sidecar.py` (use `tmp_path`; build recipes with `Recipe(steps=[Step(op="exposure", params={"ev": 0.5})])`; call `ensure_ops_registered()` first):
  - `test_sidecar_path_appends_suffix`: `sidecar_path(Path("a/photo.jpg")) == Path("a/photo.jpg.photoai.json")`.
  - `test_round_trip`: `save_recipe` then `load_recipe` returns steps with exposure `ev == 0.5`.
  - `test_missing_file_returns_none`.
  - `test_save_leaves_no_temp_file`: after save, `list(tmp_path.iterdir())` contains only the sidecar.
  - `test_invalid_json_raises` / `test_wrong_shape_raises` (`[]`, and `{"version":1}`) / `test_unknown_version_raises` (`version: 99`) / `test_unknown_op_raises` (step op `"nope"`): each `pytest.raises(SidecarError)`.
  - `test_out_of_range_param_is_clamped`: file with `ev: 99` loads with `ev == ` the exposure param max.
  - `test_failed_load_does_not_modify_file`: corrupt file bytes unchanged after the raising load.
  - `test_save_into_missing_folder_raises_sidecar_error`.
- [ ] **Step 2: Run** `pytest tests/core/test_sidecar.py -v`. Expected: FAIL (import error).
- [ ] **Step 3: Implement** the signatures above. Wrap `json.JSONDecodeError`, `pydantic.ValidationError`, `UnknownOpError`, `UnknownParamError`, `OSError` into `SidecarError` (specific `except` clauses, `raise ... from exc`). Write temp via `tempfile.NamedTemporaryFile(dir=sidecar.parent, delete=False)` then `os.replace`; remove the temp file if the write fails.
- [ ] **Step 4: Run** the same command. Expected: all PASS.

### Task 2: `EditorSession.set_recipe`

**Files:**
- Modify: `src/photoai/ui/editor_session.py`
- Test: `tests/ui/test_editor_session.py`

**Interfaces:**
- Consumes: `validate_recipe`.
- Produces: `EditorSession.set_recipe(self, recipe: Recipe) -> None` and `EditorSession.reset_recipe(self) -> None` (restores `_seeded_recipe()`); both validate, emit `recipe_changed`, start the debounce and call `reset_history()`.

- [ ] **Step 1: Write failing tests** (existing `_ev` helper):
  - `test_set_recipe_replaces_recipe_and_emits`: `waitSignal(session.recipe_changed)`; `_ev(session) == 0.5` after.
  - `test_set_recipe_clears_undo_history`: `set_param` first, then `set_recipe(...)`; `session.can_undo is False`.
  - `test_reset_recipe_restores_defaults`: after `set_param("exposure","ev",1.0)`, `reset_recipe()` gives `_ev == 0.0`.
- [ ] **Step 2: Run** `pytest tests/ui/test_editor_session.py -v`. Expected: FAIL (`AttributeError`).
- [ ] **Step 3: Implement** both methods; `reset_recipe` delegates to `set_recipe(_seeded_recipe())`.
- [ ] **Step 4: Run** same command. Expected: PASS.

### Task 3: MainWindow save action and auto-load

**Files:**
- Modify: `src/photoai/ui/main_window.py` (`_build_actions`, `set_image`, new `save_edits`)
- Test: `tests/ui/test_main_window_io.py`

**Interfaces:**
- Consumes: `sidecar.save_recipe`, `sidecar.load_recipe`, `SidecarError`, `session.set_recipe`, `session.reset_recipe`.
- Produces: `MainWindow.save_edits(self) -> None`; `self._save_edits_action` (`QKeySequence.StandardKey.Save`, disabled until a photo with a path is loaded, added to `self.addActions`).

- [ ] **Step 1: Write failing tests** (`ImageData(pixels=...)` as in the existing test; write a real tiny PNG to `tmp_path` or pass `path=tmp_path/"p.png"` — the path need not exist for `set_image`):
  - `test_save_edits_disabled_until_photo_loaded`.
  - `test_save_edits_writes_sidecar`: `set_image(data, path)`, `session.set_param("exposure","ev",0.5)`, `save_edits()`; `sidecar_path(path)` exists.
  - `test_reopen_restores_edits`: after the save, new `MainWindow`, `set_image(data, path)`; `window._adjustments_panel.slider_for("exposure","ev")` value equals 0.5 and `window.session.can_undo is False`.
  - `test_set_image_without_sidecar_resets_recipe`: photo A with sidecar (ev 0.5), then photo B path with none; `_ev == 0.0`.
  - `test_bad_sidecar_still_opens_photo_and_keeps_file`: write `"{"` to the sidecar; `set_image` does not raise, `window.image is not None`, recipe default, file bytes unchanged. Patch `QMessageBox.critical`/toast so no modal blocks (monkeypatch `window._toast.show_message`; use the toast, not a modal, for this error).
  - `test_save_edits_failure_shows_error_not_crash`: save into a missing folder path; monkeypatched `QMessageBox.critical` is called.
- [ ] **Step 2: Run** `pytest tests/ui/test_main_window_io.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Action label "Save edits". `save_edits`: no-op if `_image_path is None`; on success toast `Saved edits`; on `SidecarError` log and `QMessageBox.critical(self, "Save edits", str(exc))`. In `set_image`, after `set_source` and before the crop-preset recompute: if `path` is not None, try `load_recipe(path)`; `None` -> `session.reset_recipe()`; recipe -> `session.set_recipe(recipe)`; `SidecarError` -> log, toast the message, `session.reset_recipe()`. If `path` is None call `reset_recipe()`. After loading call `self._show_crop_preset_of_recipe()` instead of recomputing a preset when a sidecar was loaded; keep the existing preset logic only when no sidecar was applied. Keep `reset_history()` after.
- [ ] **Step 4: Run** same command, then the full suite `pytest`. Expected: all PASS.

### Task 4: Docs and gate

**Files:**
- Modify: `docs/ROADMAP.md:194` (tick 1.9), `docs/user-guide.md` (one short section on `Ctrl+S` and the sidecar file).

- [ ] **Step 1:** Tick 1.9 and add the user-guide section.
- [ ] **Step 2: Run** `ruff check --fix && ruff format && ty check && pytest`. Expected: all clean/PASS.
- [ ] **Step 3:** Stop. Do not commit unless the user asks.
