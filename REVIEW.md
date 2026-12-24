# Chiaro MVP code review

Reviewed on 2026-12-23 at commit `e1f9a61` (`feature/save-load-edits`), on Windows 11, Python 3.15.2.
No source code was changed.

## Summary

The structure is sound: `core/` has no Qt imports, operations are pure functions, recipes are validated, and 309 tests, the linter and the type checker pass. But **the MVP does not yet deliver its main promise**:

- **Exported photos contain none of the user's edits.**
- **Exporting can overwrite the original photo**, and a failed export can leave it empty.
- **There is no AI.** The repository has no neural network, analysis or training code.

The privacy guarantee holds today: I found no network access in the app. The roadmap would break it, because it plans cloud AI providers.

| Severity | Count | Findings |
| --- | --- | --- |
| Critical | 2 | F1, F2 |
| High | 5 | F3 to F7 |
| Medium | 13 | F8 to F20 |
| Low | 9 | F21 to F29 |

### Top 5 actions

1. **Render the recipe at full resolution when exporting** (F1).
2. **Protect the original file**: refuse to export onto it, and write exports through a temporary file (F2).
3. **Let users remove location data on export**, ideally by default (F4).
4. **Stop clearing the preview cache on every slider move** (F5). In the measured case an update drops from 415 ms to 38 ms.
5. **Decide what the product claims about AI and privacy**, then align the README, the UI text and the roadmap (F3).

## Fix status

Updated on 2026-12-23 at commit `f8ce390` (`fix/mvp-review`): **26 fixed, 1 partly fixed, 2 open**. The rest of this document describes the code as reviewed, before these fixes.

| Finding | Status | Commits | Notes |
| --- | --- | --- | --- |
| F1 Export ignores edits | Fixed | `5c7eabe` | |
| F2 Export can destroy the original | Fixed | `5c7eabe` | |
| F3 AI claims and privacy | Fixed | `090353f`, `840cbf2`, `8236590` | The texts now say local-only and the AI checklist is hidden. The AI feature itself does not exist yet. |
| F4 Location in exports | Fixed | `cbfad23` | Location is left out by default. |
| F5 Preview cache | Fixed | `117e011` | |
| F6 Color profiles | Fixed | `7a4875d` | |
| F7 16-bit grayscale | Fixed | `81ebc31` | 32-bit grayscale is refused with a message. |
| F8 Sharpening in the preview | Fixed | `558c021` | |
| F9 100% zoom | Fixed | `4d69609`, `8ace0b3` | A fitted photo still uses the preview. |
| F10 Damaged saved edits | Fixed | `274083c` | |
| F11 Unsaved edits | Fixed | `874cc10` | |
| F12 Rotation corners and crop presets | Fixed | `c03e351` | |
| F13 Highlights | Fixed | `00a11f8` | |
| F14 Memory use | Fixed | `f9ce0a1` | Photos above 160 megapixels are refused. Sizes near the limit were not tested. |
| F15 Slow full-size rendering | Fixed | `f9ce0a1` | |
| F16 Unused web engine | Fixed | `4b7231f` | |
| F17 Pixmaps outside the main thread | Fixed | `e3b2373` | |
| F18 Silently dropped data | Fixed | `73d7a1c` | Chiaro now shows a message. 16-bit color is still reduced to 8-bit. |
| F19 CI | Fixed | `a87284c`, `36c9e2d` | Checked locally; results on GitHub were not seen. |
| F20 Missing tests | Fixed | `f8ce390` and the fixes above | |
| F21 Pillow vulnerability | **Open** | `ed702e3` | No fixed Pillow release yet. Dependabot will check weekly once its file is on `main`. |
| F22 Rounding | Fixed | `86a18ae` | |
| F23 Line after a 90° rotation | Fixed | `c03e351` | |
| F24 Closing during an export | Fixed | `19f17df` | |
| F25 Paths in logs | Fixed | `eb7fdaa` | Error and warning messages can still contain the full path. |
| F26 Settings file | **Partly** | `d6aa2c6` | Invalid settings no longer stop the app. To do when packaging: a per-user settings folder. |
| F27 Unused code | Fixed | `01e74d9` | The hidden AI checklist and scan overlay are kept for the AI feature. |
| F28 `MainWindow` has too many jobs | **Open** | | To do with the next change to opening or saving. |
| F29 Docs and repository settings | Fixed | `93d1ed9` | |

## Repository map

| Part | Role |
| --- | --- |
| `src/photoai/app.py` | Entry point (`photoai` command, `photoai.app:main`) |
| `src/photoai/config.py`, `log.py` | Optional TOML and environment settings; logging to the console |
| `src/photoai/core/` | Image loading and saving, 10 operations, recipe model, operation registry, renderer, undo history, saved-edits file ("sidecar") |
| `src/photoai/ui/` | Main window, editor session, background jobs, canvas, panels, export dialog |
| `src/photoai/ai/`, `analysis/` | Empty packages |
| `tests/` | pytest and pytest-qt |

- **GUI framework:** PySide6 6.12.1 (Qt 6).
- **ML framework:** none. There is no model file, inference code or training code.
- **Runtime dependencies:** numpy 2.5.5, opencv-python-headless 5.1.0.95, pillow 13.0.0, pydantic 2.14.4, pyside6 6.12.1.
- **Development dependencies:** pytest, pytest-qt, ruff, ty, pre-commit.

**Data flow**

1. **Open:** `MainWindow._start_load` → `LoadImageJob` (background) → `image_io.load` → float32 RGB pixels plus EXIF and ICC profile.
2. **Restore:** `MainWindow.set_image` loads `photo.jpg.photoai.json` if it exists.
3. **Edit:** slider → `EditorSession.set_param` → 50 ms delay → `RenderPreviewJob` (background) → `Renderer` on a copy with a 1600 px long edge → canvas and histogram.
4. **Export:** `ExportDialog` → `SaveImageJob` → `image_io.save`. **The recipe is never used in this step.**

## Product guarantees

| Guarantee | Verdict | Evidence |
| --- | --- | --- |
| Privacy: no network, telemetry or downloads | **Holds today, at risk** | No network code in `src/`. With the main window open, Python's `socket`, `ssl` and `http.client` were not loaded, and neither were Qt's Network or WebEngine libraries. Risks: F3, F16. |
| The original is never altered | **Broken** | Editing never changes the source pixels, but export can overwrite the file (F2). |
| Disabling a fix fully removes its effect | **Holds in the renderer** | For all 10 operations, a disabled step gave bit-identical output to no step, in preview and full resolution. The UI has no working on/off switch yet (F3). |
| Export matches the preview | **Broken** | A test edit showed pixel value 200 in the preview and 100 in the exported file (F1). F6 and F8 would remain after fixing F1. |

## Findings

**Status** says how each finding was checked: *reproduced* (I ran it), *confirmed by reading*, or *unsure*. Effort is small, medium or large.

### Critical

#### F1. Export ignores all edits
- **Where:** `src/photoai/ui/main_window.py:397`, `src/photoai/ui/workers.py:92`
- **Problem:** `_start_save` passes the originally loaded image to `SaveImageJob`. The recipe is never rendered for export.
- **Why it matters:** the user edits, exports, sees "Exported …" and gets the unedited photo. `docs/user-guide.md:14` mentions this; the app does not.
- **Fix:** give `SaveImageJob` the recipe and call `Renderer().render(pixels, recipe, preview=False)` in the worker before saving. Use a new `Renderer`, not the preview's. Add a test that edits, exports and checks pixels; the current export test only checks that a file exists.
- **Effort:** small. **Status:** reproduced.

#### F2. Export can overwrite or destroy the original
- **Where:** `src/photoai/ui/main_window.py:188-197`, `src/photoai/core/image_io.py:97-118`
- **Problem:** nothing stops the user from choosing the source file as the destination. The file is also written in place, so an error partway leaves a damaged file.
- **Why it matters:** the original is lost. In my test, a save that failed with "EXIF data is too long" left the existing file **empty**. The suggested name ends in `-edited` and the file dialog asks before replacing, but neither prevents the loss.
- **Fix:** reject a destination that is the same file as the source (`Path.samefile`). Write to a temporary file in the same folder, then replace the target, as `core/sidecar.py:35-41` already does.
- **Effort:** small. **Status:** reproduced (at `image_io.save` level).

### High

#### F3. The AI described to users does not exist, and the plan conflicts with the privacy promise
- **Where:** `README.md:7-12`, `src/photoai/ui/empty_state.py:56`, `src/photoai/ui/main_window.py:81`, `docs/ROADMAP.md:25`, `docs/ROADMAP.md:248-253`
- **Problem:** the README says a neural network analyzes photos, and the opening screen says "The AI will look it over". Analyze is permanently disabled, and most checklist signals are not connected to anything. The roadmap plans to send a reduced photo to Claude or OpenAI, not to run a local network.
- **Why it matters:** users are told about a feature that is missing, and "photos never leave your computer" would become false. Model downloads are also planned (`docs/ROADMAP.md:299`).
- **Fix:** choose local-only or optional cloud. Update the README and UI text to match what works today. If cloud stays, make it off by default with explicit consent.
- **Effort:** small for the text, large for the feature. **Status:** confirmed by reading.

#### F4. Location and other metadata are always exported
- **Where:** `src/photoai/core/image_io.py:105-109`, `src/photoai/ui/export_dialog.py:233-238`
- **Problem:** all EXIF is copied to the export. The "Keep metadata" switch is shown but disabled.
- **Why it matters:** someone sharing a photo can reveal their home address. This weighs more in an app sold on privacy.
- **Fix:** enable the switch and add a parameter to `save()`. Consider removing GPS by default. Keep the ICC profile either way, because it affects colors.
- **Effort:** small. **Status:** reproduced; GPS coordinates survived export.

#### F5. The preview cache never helps
- **Where:** `src/photoai/ui/workers.py:134-135`, `src/photoai/core/pipeline.py:132-134`
- **Problem:** each job first renders an empty recipe for the "before" image using the same `Renderer`. That discards every cached step, so all 10 operations run again.
- **Why it matters:** slider lag. **Measured** on a 24 MP photo with 10 active steps, moving Sharpen: 415 ms per update now, 38 ms with the cache kept. Earlier steps gain less, because everything after them must rerun anyway.
- **Fix:** expose the cached preview base and use it for "before", building that pixmap once per photo. Add a test that runs `RenderPreviewJob` twice and counts operation calls.
- **Effort:** small. **Status:** reproduced and measured.

#### F6. Color profiles are ignored on screen and can be wrong in exports
- **Where:** `src/photoai/core/image_io.py:38-55`, `src/photoai/ui/workers.py:42-49`
- **Problem:** pixels are never converted using their ICC profile. The profile is only copied to the export. CMYK files are converted to RGB but keep their CMYK profile.
- **Why it matters:** Display P3 (common on phones) and Adobe RGB photos look wrong on the canvas but correct in other viewers after export, so the preview does not match. CMYK exports carry a profile that does not fit their pixels.
- **Fix:** convert to sRGB on load with `PIL.ImageCms` and export with an sRGB profile. A wide-gamut workflow can come later.
- **Effort:** medium. **Status:** CMYK mismatch reproduced; the display issue is confirmed by reading.

#### F7. 16-bit grayscale images turn almost completely white
- **Where:** `src/photoai/core/image_io.py:51-52`
- **Problem:** `convert("RGB")` clips 16-bit gray values at 255 instead of scaling them.
- **Why it matters:** scans and scientific images are ruined without any error. In a full-range gradient, 99.6% of pixels became white.
- **Fix:** scale 16-bit modes (`I;16` and variants) by 65535 before converting. Reject modes you do not support with a clear message.
- **Effort:** small. **Status:** reproduced.

### Medium

#### F8. Sharpening looks much stronger in the preview than at full size
- **Where:** `src/photoai/core/ops/sharpen.py:26-28`, `src/photoai/core/pipeline.py:141-143`
- **Problem:** the radius is in pixels, but the preview is smaller than the photo, so the same radius covers more of the scene.
- **Why it matters:** once F1 is fixed, exports will look softer than the preview. On a synthetic 24 MP texture, sharpening raised contrast (standard deviation) from 0.085 to 0.162 in the preview but only to 0.096 in the full render, compared at the same size. Exposure plus contrast differed by less than 1 level out of 255.
- **Fix:** define the radius at full resolution and scale it for the preview. Very small radii need a full-resolution view to judge accurately.
- **Effort:** medium. **Status:** reproduced.

#### F9. "100%" zoom shows the reduced preview, not the photo
- **Where:** `src/photoai/ui/canvas.py:142-146`
- **Problem:** zoom is relative to the 1600 px preview. For a 3000 px wide photo, "100%" displayed a 1600 px image.
- **Why it matters:** users cannot judge noise, blur or sharpness, and `docs/user-guide.md:55` promises real pixels.
- **Fix:** render the visible area at full resolution at high zoom. Until then, calculate the percentage from the original size and correct the guide.
- **Effort:** large, or small for the label. **Status:** reproduced.

#### F10. Some saved-edits files prevent a photo from opening
- **Where:** `src/photoai/core/sidecar.py:55-60`, `src/photoai/ui/main_window.py:362`, `src/photoai/ui/editor_session.py:109-111`
- **Problem:** three valid-looking or damaged files are not handled:
  - Invalid UTF-8 raises `UnicodeDecodeError`, which is not caught.
  - A recipe without a `crop` step raises `StopIteration`.
  - A recipe missing any other step opens, but moving that slider raises `KeyError`.
- **Why it matters:** in the first two cases the photo does not appear and the user gets no message. The third will also affect old files whenever a new operation is added.
- **Fix:** catch `UnicodeDecodeError` as a `SidecarError`. After loading, add missing operations at their defaults and decide how to treat duplicates.
- **Effort:** small. **Status:** reproduced.

#### F11. Unsaved edits are lost without warning
- **Where:** `src/photoai/ui/main_window.py:116-133`, `src/photoai/ui/main_window.py:457-459`
- **Problem:** opening another photo or closing the window discards edits. There is no unsaved indicator.
- **Why it matters:** lost work. The save/load design lists this as a deliberate non-goal, so it is a product decision.
- **Fix:** autosave the sidecar, or ask before discarding.
- **Effort:** medium. **Status:** reproduced for opening; confirmed by reading for closing.

#### F12. Rotation leaves black corners and breaks crop presets
- **Where:** `src/photoai/core/ops/rotate.py:26-37`, `src/photoai/ui/main_window.py:342-343`
- **Problem:** rotating enlarges the canvas with black. Crop presets are calculated from the size before rotation but applied after it.
- **Why it matters:** straightening is a core fix. At 5°, 14.5% of a 400×300 test image was black. A "1:1" crop gave 318×333 at 5° and 224×400 at 90°.
- **Fix:** crop to the largest rectangle without black areas after small rotations, and calculate presets from the rotated size.
- **Effort:** medium. **Status:** reproduced.

#### F13. Brightening destroys highlights before they can be recovered
- **Where:** `src/photoai/core/ops/exposure.py:21`, `src/photoai/core/ops/__init__.py:31-42`
- **Problem:** exposure clips at 1.0, then Highlights runs. At +1 EV, input values 0.6, 0.8 and 0.95 all became the same value.
- **Why it matters:** brightening underexposed photos is a main use case, and bright detail is lost for good. Exposure also multiplies gamma-encoded values, so +1 EV is not a true photographic stop.
- **Fix:** keep values above 1.0 between tonal steps and clip once at the end. Applying exposure in linear light would be a further improvement. Both change how existing edits look.
- **Effort:** medium. **Status:** reproduced.

#### F14. High memory use on large photos, with no size limit in the app
- **Where:** `src/photoai/core/image_io.py:52-53`, `src/photoai/core/pipeline.py:94-99`
- **Problem:** pixels take 12 bytes each, and loading and rendering create extra full-size copies. Operations at their default value still copy the image.
- **Why it matters:** **measured** at 24 MP: 275 MiB for the pixels, and a process peak of about 2.8 GiB during a full render, which includes test overhead. Pillow only refuses images above about 179 MP, where the pixels alone need 2 GiB. A crash on huge files is *suspected*, not tested.
- **Fix:** set an explicit pixel limit with a clear message, skip steps at their defaults, clip in place, and consider rendering exports in strips.
- **Effort:** medium. **Status:** measured at 24 MP.

#### F15. Full-resolution rendering is slow
- **Where:** `src/photoai/core/pipeline.py:94-99`, `src/photoai/core/ops/_color.py:16-34`
- **Problem:** **measured** 5.5 s for a 24 MP render with 10 active steps (one run), and 0.43 s when every step is at its default.
- **Why it matters:** this cost becomes visible once F1 is fixed. It runs in the background, so the window should stay responsive.
- **Fix:** skip default steps first, then profile. Repeated brightness calculations and power functions are *suspected* hot spots.
- **Effort:** medium. **Status:** measured.

#### F16. The app installs a full web browser engine it never uses
- **Where:** `pyproject.toml:12`
- **Problem:** `pyside6` also installs the Addons, PDF and WebEngine packages. The installed folder is 655 MB.
- **Why it matters:** larger downloads and more network-capable code to patch, in an app that promises to stay offline.
- **Fix:** depend on `pyside6-essentials`. It contains every Qt module the app imports: Core, Gui, Widgets and Svg.
- **Effort:** small. **Status:** confirmed; not tested with the smaller package.

#### F17. Qt pixmaps are created outside the main thread
- **Where:** `src/photoai/ui/workers.py:136-137`
- **Problem:** `RenderPreviewJob` builds `QPixmap` objects in a worker. Qt's documentation limits them to the main thread; `QImage` is the safe type.
- **Why it matters:** possible crashes or blank images on some platforms. I saw no failure on Windows.
- **Fix:** emit `QImage` from the worker and convert it in `_on_preview_finished`, which I confirmed runs on the main thread.
- **Effort:** small. **Status:** thread use reproduced; the crash risk is unsure.

#### F18. Transparency, 16-bit color and extra pages are silently dropped
- **Where:** `src/photoai/core/image_io.py:51-52`, `src/photoai/core/image_io.py:60`
- **Problem:** transparent pixels show their hidden color, 16-bit color is reduced to 8-bit, and only the first page of a TIFF is loaded.
- **Why it matters:** quality or content is lost without notice, and TIFF is offered "For print".
- **Fix:** tell the user what is not supported. Then blend transparency onto a background, and consider 16-bit input and output.
- **Effort:** small for messages, large for 16-bit. **Status:** reproduced.

#### F19. CI would reject the current code, and it runs late
- **Where:** `src/photoai/core/image_io.py:60`, `src/photoai/core/ops/_color.py:25,30`, `.github/workflows/ci.yml:3-7`, `.github/workflows/ci.yml:27`
- **Problem:** two committed files fail `ruff format --check`. CI runs only for pull requests to `main` and version tags, not for `develop`. `uv sync` runs without `--locked`, so CI can use versions that differ from the lock file.
- **Why it matters:** problems surface only at release time.
- **Fix:** format the two files, also run CI for `develop`, and use `uv sync --locked`.
- **Effort:** small. **Status:** formatting reproduced on the committed files; CI itself was not run.

#### F20. Tests miss the main user promises
- **Where:** `tests/ui/test_main_window_layout.py` (export test), `tests/ui/test_render_preview_job.py`, `tests/core/test_image_io.py`
- **Problem:** no test covers edited exports, preview versus full-size output, exporting onto the source, cache use through the real job, ICC profiles, GPS removal, or 16-bit, CMYK and transparent files.
- **Why it matters:** 309 tests pass while F1, F2 and F5 are present. The cache is tested only in isolation.
- **Fix:** add one failing test with each fix, starting with open → edit → export → compare.
- **Effort:** medium. **Status:** confirmed by reading.

### Low

#### F21. Known vulnerability in Pillow 13.0.0
- **Where:** `uv.lock` (pillow 13.0.0)
- **Problem:** CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9) can crash programs that use `ImageMath` division on crafted images.
- **Why it matters:** little today, because Chiaro does not call `ImageMath`. The other locked runtime packages I queried had no advisory in the OSV database.
- **Fix:** update Pillow when a fixed version is released (none was listed on the review date), and add an automatic dependency check.
- **Effort:** small. **Status:** confirmed in OSV.

#### F22. Rounding darkens edited photos slightly
- **Where:** `src/photoai/core/image_io.py:60`
- **Problem:** converting to 8-bit cuts off decimals instead of rounding, an average loss of half a level out of 255. Unedited photos are unaffected.
- **Why it matters:** a small, consistent error. One test currently expects it (0.5 → 127).
- **Fix:** round before converting and update that test.
- **Effort:** small. **Status:** reproduced.

#### F23. A 90° rotation adds a black line along one edge
- **Where:** `src/photoai/core/ops/rotate.py:23-37`
- **Problem:** the rotation center is half a pixel off. An all-white test image got a fully black top row, and one row of the photo is lost.
- **Why it matters:** a visible dark line on bright photos.
- **Fix:** use the pixel center `((w-1)/2, (h-1)/2)`, and `np.rot90` for exact multiples of 90°.
- **Effort:** small. **Status:** reproduced.

#### F24. Closing during an export blocks the window and logs an error
- **Where:** `src/photoai/ui/main_window.py:457-459`, `src/photoai/ui/workers.py:98`
- **Problem:** closing waits up to 1 second on the UI thread. If the export takes longer, its final signal raises "Signal source has been deleted".
- **Why it matters:** in my test the PNG was still complete, but the user gets no confirmation.
- **Fix:** ask the user, or keep the window open until the export finishes.
- **Effort:** small. **Status:** reproduced.

#### F25. File paths appear in normal logs
- **Where:** `src/photoai/ui/workers.py:62,69-74,90,97`, `src/photoai/ui/main_window.py:385,395`, `src/photoai/core/sidecar.py:47`
- **Problem:** full paths, which can include names, are logged at INFO level.
- **Why it matters:** limited, because logs only go to the console. It matters if users share them or a log file is added. No image data is logged.
- **Fix:** log the file name only, or move paths to DEBUG.
- **Effort:** small. **Status:** confirmed by reading.

#### F26. Settings are read from the current folder, and errors stop the app
- **Where:** `src/photoai/config.py:84,105`, `src/photoai/app.py:19`
- **Problem:** a `photoai.toml` in whatever folder the app starts from is used. An invalid one ends the app with a traceback before any window opens.
- **Why it matters:** confusing for packaged builds. The settings are harmless (log level and preview size), so this is not a security problem today.
- **Fix:** use a per-user settings folder and show a readable error.
- **Effort:** small. **Status:** confirmed by reading.

#### F27. Unused and duplicated code
- **Where:**
  - `src/photoai/ui/main_window.py:45` repeats the supported formats from `core/image_io.py:18`.
  - `src/photoai/core/recipe.py:47-54` (`to_json`, `from_json`), `EditorSession.reset_param` and `Canvas.clear_images` are not used by the app.
  - `beginner_params` and `more_params` in `core/ops/catalog.py` are never read by the UI.
  - The scan overlay in `ui/canvas.py:208-221` and most of `ui/panels/ai_checklist.py` wait for the AI feature.
- **Why it matters:** `AGENTS.md` asks to avoid code without a real use, and the format lists can drift apart.
- **Fix:** share one format list, delete the unused helpers, and keep the checklist only if the AI work is next.
- **Effort:** small. **Status:** confirmed by search.

#### F28. `MainWindow` has too many jobs
- **Where:** `src/photoai/ui/main_window.py` (496 lines)
- **Problem:** it handles layout, loading, saving, sidecars, crop logic and status text.
- **Why it matters:** F1, F2, F10 and F11 all add logic here, which makes it harder to test.
- **Fix:** while fixing those, move opening, saving and sidecar handling into a small document class. No separate refactor is needed.
- **Effort:** medium. **Status:** confirmed by reading.

#### F29. Outdated docs and repository settings
- **Where:** `docs/development.md:77-87`, `docs/ROADMAP.md:27`, `AGENTS.md:30`, `.gitignore`
- **Problem:** the development guide says the renderer, adjustments panel and history do not exist. The roadmap names Pyright, but the project uses ty. `AGENTS.md` points to a "Commands" section it does not contain. `.idea/` is not ignored. Without a `.gitattributes`, 12 files in `src/` and `tests/` have Windows line endings locally, which adds 7 false failures to the local format check.
- **Why it matters:** misleads contributors and coding agents.
- **Fix:** update the docs, ignore `.idea/`, and add `* text=auto eol=lf` to `.gitattributes`.
- **Effort:** small. **Status:** confirmed.

## Measurements

Synthetic 6000×4000 JPEG on this computer. These are indicative, not a formal benchmark.

| Operation | Time | Runs |
| --- | --- | --- |
| Load | 349 ms | median of 3 |
| First preview, 10 active steps | 409 ms | 1 |
| Move Sharpen, as shipped | 415 ms | median of 15 |
| Move Sharpen, cache kept | 38 ms | median of 15 |
| Full-resolution render, 10 active steps | 5,468 ms | 1 |
| Full-resolution render, all defaults | 429 ms | 1 |
| Save JPEG / PNG | 228 ms / 1,765 ms | 1 each |

Loading, preview rendering and saving run in the background. Slider moves use the reduced preview, not the full-resolution photo. On the main thread I found only small work: the histogram (limited to a 256 px image) and reading the sidecar. I did not measure these.

## Check results

| Check | Result |
| --- | --- |
| `pytest -q` | 309 passed, 6 deprecation warnings (`QDragEnterEvent` in a test) |
| `ruff check .` | Passed |
| `ruff format --check .` | **Failed:** 9 files locally; 2 in the committed content (F19) |
| `ty check` | Passed; it covers `src` only, not `tests` |

## Checked and found fine

- No pickle, `eval`, shell commands or model loading.
- EXIF orientation is applied on load and reset on export.
- An embedded EXIF thumbnail was removed on export, so it cannot reveal cropped content.
- A truncated JPEG raises an error instead of loading partially.
- Sidecar files are written safely through a temporary file, and out-of-range values are limited.

## Not reviewed or not verified

- **AI topics:** model loading, model reloading and training/inference preprocessing do not apply yet, because that code does not exist.
- **Platforms:** nothing was run on macOS or Linux, or on a real display. UI checks used Qt's offscreen mode.
- **Network traffic:** I checked code and loaded modules but did not capture traffic. Native file dialogs, which can contact cloud drives through the operating system, were not tested.
- **Dependencies:** I did not audit their source code. The advisory check covered the runtime packages (except `annotated-types`, `typing-extensions` and `typing-inspection`), not development tools. Libraries bundled inside the Qt, OpenCV and Pillow packages were not checked separately.
- **Malformed files:** only a truncated JPEG and a few unusual formats were tried. There was no fuzzing and no test with images near the size limit.
- **Real photos:** color profile findings were not compared visually with real Display P3 or Adobe RGB photos.
- **CI and GitHub settings:** I read the workflow but did not check past runs or branch protection.
- **Partly read:** for several UI widget tests I read the test names, not every line. The `docs/superpowers/plans` files and the canvas and TOML design specs were not reviewed.
