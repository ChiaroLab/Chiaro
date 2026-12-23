    # AI Photo Editor — Roadmap & Cursor Plan

Oct 4, 2026 · @Tommaso Ferrario

## Overview

A desktop photo editor in Python where an "Analyze" button diagnoses what is wrong with a photo and proposes a **recipe**: an ordered list of fixes, each with its own sliders, that the user can toggle, tune, or reset. The whole roadmap is seven phases (0 to 6), each small enough to run as a sequence of Cursor tasks.

**Guiding principles**

- **AI proposes, the user decides.** The AI never edits pixels directly. It returns parameters for the same non-destructive operations the user controls by hand, so every fix stays adjustable.
- **Non-destructive from day one.** The original image is never modified; the edit is a list of operations re-rendered on demand.
- **Fast feedback.** Sliders render on a downscaled preview; the full-resolution render runs only on export.
- **Two layers of diagnosis.** Cheap, deterministic image metrics (histogram, blur, noise, color cast) run first; a lightweight neural network then catches problems the metrics miss.
- **Local-only.** Analysis and editing run on the user's computer. Photos, and data derived from them, are never sent over the network.

**Tech stack**

| Layer | Choice | Why |
| --- | --- | --- |
| Language & env | Python 3.15, `uv` | Fast installs, lockfile, one tool for venv + deps |
| UI | PySide6 (Qt 6) | Native desktop, `QGraphicsView` for zoom/pan, mature slider/dock widgets |
| Image processing | NumPy, OpenCV, Pillow | Vectorized ops; OpenCV for denoise, color spaces, geometry |
| RAW support (later) | `rawpy` | Optional, Phase 6 |
| Data models | Pydantic v2 | Typed recipe schema, validates AI output |
| AI: problem detection | Lightweight neural network on ONNX Runtime | Runs offline; photos never leave the computer |
| AI: heavy fixes (later) | ONNX Runtime models (denoise, upscale, segmentation) | Runs offline, no PyTorch dependency at runtime |
| Quality | Ruff, Pyright, pytest, pytest-qt | Fast lint, types, UI tests |
| Packaging | PyInstaller (or Briefcase) | Single-folder app for macOS/Windows |

## Architecture

Four layers with one-way dependencies: the UI talks to the editing engine and the AI layer, and both of those speak the same `Recipe` model. Keeping `core/` free of Qt imports means it is testable with plain pytest and reusable later (CLI, batch mode, web).

&#91;embedded content: architecture · 4 layers, one shared Recipe\]

Arrows show import direction: the UI calls the AI and analysis layers, and every edit, by hand or by AI, renders through the Recipe in `core/`.

```
photo-ai-editor/
├── AGENTS.md                  # project brief for Cursor's agent
├── .cursor/rules/             # scoped rules (python, ui, ai, tests)
├── docs/ROADMAP.md            # this doc, exported
├── pyproject.toml / uv.lock
├── src/photoai/
│   ├── app.py                 # entry point, QApplication
│   ├── core/                  # NO Qt imports
│   │   ├── image_io.py        # load/save, EXIF, color profile
│   │   ├── ops/               # one module per operation (exposure.py, white_balance.py, ...)
│   │   ├── registry.py        # op name -> function + param schema
│   │   ├── recipe.py          # Pydantic: Recipe, Step, Param
│   │   ├── pipeline.py        # render(image, recipe, preview=True)
│   │   └── history.py         # undo/redo stack of recipes
│   ├── analysis/              # deterministic metrics -> Diagnosis
│   │   ├── metrics.py         # exposure, contrast, cast, blur, noise, tilt
│   │   └── diagnose.py
│   ├── ai/
│   │   ├── detector.py        # ProblemDetector protocol, FakeDetector
│   │   ├── onnx_detector.py   # local inference
│   │   ├── prompts.py
│   │   └── advisor.py         # metrics + detections -> Recipe
│   └── ui/
│       ├── main_window.py
│       ├── canvas.py          # QGraphicsView, zoom/pan, before/after
│       ├── panels/            # adjustments, ai_fixes, histogram
│       └── workers.py         # QThreadPool jobs (render, analyze)
└── tests/
    ├── fixtures/images/       # small sample photos with known problems
    ├── core/  analysis/  ai/  ui/
```

**Key contracts**

- `Step = {op: str, enabled: bool, params: dict[str, float], source: "user" | "ai", reason: str | None}`
- `Recipe = list[Step]`, rendered in order by `pipeline.render()`.
- Each op declares its params with min/max/default/step, so the UI builds sliders automatically and the AI's output can be clamped and validated against the same schema.

## Phase 0 — Set up Cursor and the project

Goal: an empty but runnable app window, with Cursor already knowing the architecture and conventions, before any feature work. Do steps 0.1–0.4 by hand; let Cursor's agent do 0.5 onward.

**Exit gate:** `uv run photoai` opens a blank window; `uv run pytest`, `ruff check` and `pyright` all pass; rules show up in Cursor Settings › Rules.

- [x] **0.1 Install Cursor** from cursor.com, sign in, and import your VS Code settings/extensions when prompted. Install the Python extension (Cursor ships its own fork; accept the suggested one).
- [x] **0.2 Configure Cursor** — Settings › Models: pick one strong model for Plan mode and a fast one for small edits. Turn on Privacy Mode if you'd rather your code isn't retained. Learn the four modes: **Agent** (edits files), **Ask** (read-only, for learning the codebase), **Plan** (researches, asks questions, writes a reviewable plan, then builds), **Debug** (runtime evidence for tricky bugs). `Shift+Tab` cycles them.
- [x] **0.3 Add User Rules** (Settings › Rules › User Rules), global across projects, e.g. "Prefer small diffs. Explain trade-offs before large refactors. Never add dependencies without saying so."
- [x] **0.4 Create the repo**: install `uv`, then `uv init --package photo-ai-editor`, `git init`, first commit, push to GitHub.
- [x] **0.5 Write `AGENTS.md`** at the repo root (Cursor reads it automatically; keep it short, because it's loaded into every chat). Template below.
- [x] **0.6 Add scoped rules** in `.cursor/rules/` — they must be `.mdc` files; plain `.md` files there are silently ignored. Each has frontmatter with `description`, `globs`, `alwaysApply`.
- [x] **0.7 Bootstrap tooling** with the agent (prompt below).
- [x] **0.8 Add sample images** to `tests/fixtures/images/`: \~10 small JPEGs that are underexposed, overexposed, blue-cast, low-contrast, noisy, blurry, tilted, and one "good" control. These drive every later test.
- [x] **0.9 Commit** and tag `v0.0.1`.

**`AGENTS.md` template**

```markdown
# Photo AI Editor
Desktop photo editor (Python 3.15, PySide6). An AI advisor diagnoses photos
and proposes an editable recipe of non-destructive fixes.

## Commands
- Run: `uv run photoai`
- Test: `uv run pytest -q`
- Lint/format: `uv run ruff check --fix . && uv run ruff format .`
- Types: `uv run pyright`

## Architecture (dependency direction: ui -> ai/analysis -> core)
- `core/`: image I/O, ops, Recipe model, pipeline. NO Qt imports.
- `analysis/`: deterministic metrics -> Diagnosis.
- `ai/`: ProblemDetector protocol + local inference; advisor builds a Recipe.
- `ui/`: Qt widgets only; heavy work runs in `ui/workers.py`.

## Conventions
- Images are float32 NumPy arrays, RGB, range [0, 1], shape (H, W, 3).
- Every op is a pure function `op(img, **params) -> img`, registered in `core/registry.py` with param min/max/default.
- Never mutate the original image. Never block the UI thread.
- Every new op or metric gets a pytest using `tests/fixtures/images`.
- Ask before adding a dependency.
```

**Rule files**

```markdown
# .cursor/rules/core.mdc
---
description: Image processing core and ops
globs: src/photoai/core/**/*.py, src/photoai/analysis/**/*.py
alwaysApply: false
---
- Vectorize with NumPy/OpenCV; no Python loops over pixels.
- Ops are pure, typed, and clip output to [0, 1].
- Convert to OpenCV's BGR/uint8 only inside the op, and convert back.
```

```markdown
# .cursor/rules/ui.mdc
---
description: PySide6 UI code
globs: src/photoai/ui/**/*.py
alwaysApply: false
---
- Use signals/slots; no business logic in widgets.
- Rendering and AI calls go through QThreadPool workers.
- Debounce slider changes (~50 ms) before re-rendering the preview.
```

```markdown
# .cursor/rules/ai.mdc
---
description: Local AI detection and advisor
globs: src/photoai/ai/**/*.py
alwaysApply: false
---
- Inference runs on this computer; never send photos or data derived from them over the network.
- Detectors implement the ProblemDetector protocol; UI never imports a detector directly.
- Model output is parsed into Pydantic models and clamped to each op's param range.
- Tests use FakeDetector.
```

**Cursor prompt — 0.7 bootstrap (Agent mode)**

```
Read @AGENTS.md. Set up the project skeleton:
1. pyproject.toml: Python 3.15, deps pyside6, numpy, opencv-python-headless, pillow, pydantic;
   dev deps pytest, pytest-qt, ruff, pyright. Console script `photoai = photoai.app:main`.
2. Create the folder structure from AGENTS.md with empty __init__.py files.
3. app.py: a QMainWindow titled "Photo AI Editor", 1280x800, with an empty central widget.
4. Configure ruff (line length 100, isort) and pyright (strict for core/).
5. One smoke test that the window opens (pytest-qt).
6. A GitHub Actions workflow running ruff, pyright and pytest on push.
Run the tests and linters and fix any failures before finishing.
```

## Phases 1–6 — Build plan

Each phase ends in something you can use, and each task is sized for one Cursor chat. Start a fresh chat per task, use **Plan mode** for tasks marked (P), and commit after each one.

&#91;embedded content: roadmap · 7 phases, each with an exit gate\]

Don't start a phase until the previous gate passes; the gate criteria are spelled out under each phase below.

### Phase 1 — Manual editor MVP

Goal: open a photo, adjust it with sliders, undo, export. No AI yet, but the recipe engine the AI will drive is built here.

**Exit gate:** edit a 24 MP JPEG with no visible slider lag on the preview; export matches the preview; undo/redo works.

- [x] **1.1 Image I/O** — load JPEG/PNG/TIFF to float32 RGB, honor EXIF orientation, save with quality option, keep EXIF on export.
- [x] **1.2 Recipe model + op registry (P)** — Pydantic `Param`, `Step`, `Recipe`; registry decorator declaring param ranges.
- [x] **1.3 Basic ops** — exposure, contrast, highlights, shadows, white balance (temperature/tint), saturation, vibrance, sharpening, rotate/straighten, crop.
- [x] **1.4 Pipeline** — `render(img, recipe, preview)` with a cached downscaled preview (long edge \~1600 px) and per-step result caching.
- [x] **1.5 Canvas** — `QGraphicsView` with fit/100%/zoom-to-cursor, pan, and hold-`\` for before/after.
- [x] **1.6 Adjustments panel** — sliders auto-generated from the registry, double-click to reset, debounced re-render in a worker.
- [x] **1.7 History** — undo/redo of recipe states (`Ctrl+Z`/`Ctrl+Shift+Z`).
- [x] **1.8 Histogram widget** — live RGB + luminance histogram of the preview.
- [x] **1.9 Save/load edits** — store the recipe as a JSON sidecar (`photo.jpg.photoai.json`).

```
(1.2, Plan mode) Read @AGENTS.md and @src/photoai/core. Design core/recipe.py and core/registry.py:
- Param(name, min, max, default, step, label), Step(op, enabled, params, source: "user"|"ai", reason),
  Recipe(steps) with JSON round-trip.
- A @register_op(name, params=[...]) decorator; registry.get(name) returns the function and its params.
- Validation that clamps params to range and rejects unknown ops.
Propose the API first; after I approve, implement it with full pytest coverage.
```

```
(1.3) Implement ops in core/ops/, one module each, registered via @register_op:
exposure(ev: -3..3), contrast(-100..100), highlights(-100..100), shadows(-100..100),
white_balance(temperature: -100..100, tint: -100..100), saturation(-100..100), vibrance(-100..100),
sharpen(amount 0..200, radius 0.5..3). Follow @.cursor/rules/core.mdc.
For each op: a test that default params are a no-op (max abs diff < 1e-4) and one directional test
using @tests/fixtures/images.
```

```
(1.6) Build ui/panels/adjustments.py: a scrollable panel that generates one labeled slider per
registered param from core.registry, grouped by op. Slider changes update the current Recipe,
debounced 50 ms, and trigger a preview render via ui/workers.py. Double-click a slider to reset it.
Wire it into main_window as a right dock. Add a pytest-qt test that moving the exposure slider
changes the recipe.
```

### Phase 2 — Diagnosis engine (no AI model yet)

Goal: fast, explainable detection of common problems, each mapped to a starting fix. This alone already makes a useful "Auto" button, and it gives the AI layer grounded numbers.

**Exit gate:** each fixture image's known problem is detected, the control image triggers nothing, and analysis runs in under 300 ms on the preview.

- [ ] **2.1 Metrics** — exposure (mean luminance, % clipped shadows/highlights), contrast (luminance std / percentile spread), color cast (gray-world deviation in Lab), saturation level, sharpness (variance of Laplacian), noise (MAD of high-pass in flat regions), tilt (dominant near-horizontal lines via Hough).
- [ ] **2.2 Diagnosis model** — `Diagnosis(problem, severity 0..1, evidence: dict, suggested_steps: list[Step])`.
- [ ] **2.3 Rules mapping** — metrics → diagnoses → initial params (e.g. cast in Lab b\* → temperature correction).
- [ ] **2.4 "Auto fix" button** — applies all suggested steps as `source="ai"`, undoable as one history entry.

```
(2.1, Plan mode) Read @AGENTS.md. Implement analysis/metrics.py with pure functions computing
exposure, clipping, contrast, color cast (gray-world in Lab), saturation, sharpness (Laplacian variance),
noise estimate and horizon tilt (Hough). Return a frozen dataclass ImageMetrics.
Then analysis/diagnose.py turning metrics into Diagnosis objects with suggested Steps using
existing ops in core.registry. Thresholds go in one config dict. Write tests that each fixture in
@tests/fixtures/images triggers its expected problem and the control triggers none.
```

### Phase 3 — Local neural network

Goal: a lightweight neural network that runs on the user's computer spots the problems the Phase 2 rules miss. It outputs the same `Diagnosis` objects, so the rules mapping turns both into fixes. No photo or data derived from it is ever sent over the network.

**Exit gate:** on the fixture set, the neural network plus metrics detects more known problems than Phase 2 alone and the control image still triggers nothing; analysis works with the network connection off; tests run without the real model through `FakeDetector`.

- [ ] **3.1 Detector interface (P)** — `ProblemDetector.detect(preview: npt.NDArray[np.float32]) -> list[Detection]`, where `Detection` is a problem and a confidence from 0 to 1.
- [ ] **3.2 Training data and training** — degrade good photos synthetically (exposure, cast, contrast, noise, blur, tilt) so labels come for free; fixed seeds; export to ONNX. Training code and its dependencies stay out of the app.
- [ ] **3.3 Shared preprocessing** — one function for resizing and normalizing, used by both training and inference, with a test that both give the same output.
- [ ] **3.4 Local inference** — ONNX Runtime on the CPU, model bundled with the app and loaded once.
- [ ] **3.5 Advisor** — merges metrics-based and model-based diagnoses, de-duplicates ops, clamps params, falls back to Phase 2 rules if inference fails. Reasons come from plain-language templates.

```
(3.1, Plan mode) Read @AGENTS.md and @.cursor/rules/ai.mdc. Design ai/detector.py:
a ProblemDetector Protocol, Detection (problem, confidence) and a FakeDetector returning
canned detections for tests. Then ai/advisor.py that: runs the detector and the metrics on the
preview, merges them into Diagnosis objects, validates and clamps steps against core.registry,
and falls back to analysis.diagnose on any inference error. Propose the design before coding.
```

```
(3.4) Implement ai/onnx_detector.py for ProblemDetector using ONNX Runtime on the CPU. Load the
bundled model once and reuse it. Fail with a clear error if the model file is missing or does not
match its checksum. Add a test that analysis succeeds with sockets disabled.
```

### Phase 4 — AI fixes panel (the core UX)

Goal: "Analyze" shows what the AI saw and a stack of fix cards the user can toggle, tune and reorder.

**Exit gate:** a first-time user can analyze a photo, turn one fix off, weaken another, and export, without reading docs.

- [ ] **4.1 Analyze flow** — button + spinner in a worker, cancellable; results replace or append to AI steps.
- [ ] **4.2 Fix cards** — one card per AI step: name, reason, on/off toggle, master **strength** slider (0–150%, scales all its params), expandable fine sliders.
- [ ] **4.3 Scene summary** — short description and detected problems at the top of the panel.
- [ ] **4.4 Compare** — per-card "show without this fix" and a global before/after split view.
- [ ] **4.5 Accept/Reset** — accept all, reset one card to AI suggestion, convert AI step to a user step.
- [ ] **4.6 Refine by chat (stretch)** — a text box ("warmer, keep the sky") that revises the current recipe. Needs a language model that runs locally; drop it if none is practical.

```
(4.2, Plan mode) Read @AGENTS.md and @.cursor/rules/ui.mdc. Build ui/panels/ai_fixes.py:
a vertical list of FixCard widgets, one per Step with source="ai". Each card shows the op label,
the reason text, an enable toggle, a strength slider 0–150% that scales params linearly from
the op's default, and a collapsible section of the op's own sliders (reuse the slider factory
from the adjustments panel). Cards are reorderable by drag. All changes go through the shared
Recipe/history so undo works. Add pytest-qt tests for toggle and strength.
```

### Phase 5 — Advanced AI fixes

Goal: fixes that need a model, not a formula, plus local (masked) edits.

**Exit gate:** each model op runs offline through ONNX Runtime, shows progress, and stays adjustable like any other step.

- [ ] **5.1 Model manager** — optional large models, downloaded only when the user asks (never automatically), with checksums and progress. Nothing about the user's photos is sent.
- [ ] **5.2 AI denoise** — ONNX denoising model as a registered op with a strength param (blend with original).
- [ ] **5.3 Upscale** — super-resolution op (e.g. a Real-ESRGAN ONNX export) applied at export time only.
- [ ] **5.4 Subject/sky masks** — segmentation model producing masks; ops accept an optional `mask` ("brighten subject", "darken sky").
- [ ] **5.5 Advisor support** — expose masked and model ops in the op schema so the advisor can propose them.

```
(5.4, Plan mode) Read @AGENTS.md. Add mask support: core/masks.py producing named masks
("subject", "sky", "background") via an ONNX segmentation model loaded by ai/models.py, cached
per image. Extend Step with an optional mask name and feather radius; pipeline.render blends the
op's output with the input using the mask. Show masks as an overlay toggle on the canvas.
Propose model choice and file layout first.
```

### Phase 6 — Polish and ship

Goal: an app someone else can install and use.

**Exit gate:** a packaged build installs on a clean machine, and the test suite passes in CI.

- [ ] **6.1 Performance pass** — profile (`py-spy`), move hot ops to OpenCV, GPU via OpenCV/ONNX where available.
- [ ] **6.2 Presets & batch** — save a recipe as a preset; apply analyze + preset to a folder.
- [ ] **6.3 RAW support** — `rawpy` loader with sensible default demosaic.
- [ ] **6.4 Settings** — model storage location, theme.
- [ ] **6.5 Packaging** — PyInstaller spec for macOS and Windows, app icon, GitHub release workflow.
- [ ] **6.6 Docs** — README with screenshots, short user guide, CHANGELOG.

## Working with Cursor on this project

The loop that works best: **Plan → review → Agent → tests → commit**, one task per chat.

1. **Pick the mode.** Ask mode to understand code ("explain how pipeline caching works"); Plan mode for anything touching 3+ files or with open design choices; Agent mode for well-scoped tasks; Debug mode when a bug needs runtime evidence.
2. **Attach context explicitly** with `@` — the files or folders the task touches, `@AGENTS.md`, and a rule if it's critical. Less, more relevant context beats the whole repo.
3. **Give it a contract.** End prompts with "write tests first" or "run pytest and ruff and fix failures before finishing" so the agent checks its own work.
4. **Review every diff.** Accept hunks one by one; reject anything outside the task's scope.
5. **When a result is wrong, go back to the plan.** Revert, make the plan more specific, rerun — usually faster than chaining fix-up prompts.
6. **Commit after each green task** so you always have a clean point to revert to.
7. **Keep `AGENTS.md` alive.** When you correct the agent twice on the same thing, add one line to `AGENTS.md` or a rule. Rules in context don't guarantee adherence, so keep the important ones short and restate them in the prompt for critical tasks.
8. **Try the extras once you're comfortable:** the `agent` CLI in the terminal (same modes and rules), Cloud Agents for long tasks like the packaging setup, and MCP servers for docs lookup.

**What to evaluate about Cursor itself** (since that's half the point): note per phase where it saved time, where it needed hand-holding, how well it followed the rules, and how Plan mode compared with going straight to Agent.

## Risks, open decisions, stretch goals

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Slider lag on large images | Editor feels broken | Downscaled preview, per-step caching, debounce, workers (Phase 1) |
| AI suggests extreme params | Bad edits, crashes | Pydantic validation, clamping, rules fallback (3.5) |
| AI "sees" problems that aren't there | User distrust | Require a confidence threshold and cross-check with metrics; always show the reason; one-click disable |
| Local model is less accurate than a cloud model | Missed problems | Phase 2 metrics as a baseline; measure on the fixture set |
| Model files are large | Slow first run, big installer | Bundle only the small detector (3.4); large models are an explicit download (5.1) |
| Packaging Qt + OpenCV + ONNX | Release stalls at the end | Do a throwaway PyInstaller build at the end of Phase 1 |

**Open decisions**

- Desktop (PySide6) vs a local web UI (e.g. FastAPI + a JS front end) — this plan assumes desktop.
- Licence and whether the project will be public on GitHub.

**Stretch goals**

- Natural-language edits ("make it look like golden hour").
- Style transfer from a reference photo (match colors/tones).
- Object removal / inpainting.
- Learn from the user: remember which AI fixes they usually weaken or disable.
