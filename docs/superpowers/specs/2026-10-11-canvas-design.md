# 1.5 Canvas Design

## Goal

Replace the fit-only `QLabel` preview with a `QGraphicsView` canvas that supports
fit-to-window, 100% zoom, zoom-to-cursor, pan, and hold-`\` before/after compare.
Preview rendering (pipeline + numpy→pixmap) runs off the UI thread via
`ui/workers.py`.

## Scope

**In:**

- `src/photoai/ui/canvas.py` — `Canvas(QGraphicsView)`
- `RenderPreviewJob` in `src/photoai/ui/workers.py`
- `MainWindow` wiring: central widget = `Canvas`; Fit / 100% toolbar + View menu;
  load triggers `RenderPreviewJob`
- Delete `src/photoai/ui/image_view.py`
- pytest-qt coverage for zoom modes and before/after; worker signal test
- User-guide updates for zoom / pan / `\`

**Out:**

- Adjustments panel / slider debounce (1.6)
- History / undo-redo (1.7)
- Histogram (1.8)
- Recipe sidecar save/load (1.9)
- Split-view compare UI (Phase 4)
- Full-res export path changes (export still saves loaded `ImageData` until 1.6+ wires recipe)

## Decisions

| Topic | Choice |
| --- | --- |
| Off-thread work | `RenderPreviewJob`: `Renderer.render(..., preview=True)` + numpy→`QPixmap` |
| Zoom chrome | Toolbar Fit / 100% + View menu + shortcuts; wheel zoom-to-cursor; Space+drag pan |
| Legacy view | Delete `ImageView`; `Canvas` is the only preview surface |
| Scene model | Single `QGraphicsPixmapItem`; swap pixmap for before/after |

## Architecture

```
MainWindow
  owns: ImageData?, Recipe, Renderer, QThreadPool, render generation counter
  central: Canvas
  on load → RenderPreviewJob(image, recipe, renderer, generation)
  on job done (if generation matches) → canvas.set_images(before, after)

Canvas(QGraphicsView)
  scene + one QGraphicsPixmapItem
  stores before/after QPixmaps; shows after unless `\` held
  fit_to_window / zoom_100 / wheel zoom-to-cursor / Space+drag pan

RenderPreviewJob(QRunnable)
  before = render(empty Recipe) → pixmap   # downscaled original
  after  = render(current Recipe) → pixmap
  emit both (or error)
```

Dependency direction stays `ui → core`. No Qt in `core/`.

## Canvas API

```python
class Canvas(QGraphicsView):
    def set_images(self, before: QPixmap, after: QPixmap) -> None: ...
    def clear_images(self) -> None: ...
    def fit_to_window(self) -> None: ...
    def zoom_100(self) -> None: ...
    # optional for tests:
    def current_pixmap(self) -> QPixmap | None: ...
    def transform_scale(self) -> float: ...
```

- `set_images` stores both pixmaps and displays `after` unless before-mode is active.
- Zoom policy: call `fit_to_window()` when the pixmap size changes (new open / different
  preview dimensions). Same-size updates (later slider re-renders) keep the current
  transform so pan/zoom are not reset.
- Hold `\` (key press) shows `before`; release shows `after`. View transform unchanged.
- Missing before or after → key is a no-op.
- Business logic stays out of the widget; it only displays and navigates.

## Interactions

| Action | Behavior |
| --- | --- |
| Fit (`Ctrl+0`) | `fitInView` keep aspect; enter “fitted” mode |
| 100% (`Ctrl+1`) | scale = 1.0 (image pixel = device pixel); leave fitted mode |
| Wheel | zoom toward cursor (`AnchorUnderMouse`); clamp ~0.05×–32×; leave fitted mode |
| Resize while fitted | re-fit |
| Space+drag | pan (`ScrollHandDrag` while Space held); OpenHand / ClosedHand cursors |
| Hold `\` | show before pixmap; release → after |

No rubber-band selection. Without Space, left-drag does not pan.

## RenderPreviewJob

```python
class RenderPreviewJob(QRunnable):
    def __init__(
        self,
        image: ImageData,
        recipe: Recipe,
        renderer: Renderer,
        *,
        generation: int,
    ) -> None: ...

    # signals: finished(generation, before: QPixmap, after: QPixmap), error(str)
```

- Runs on `QThreadPool`.
- Builds before via `renderer.render(pixels, Recipe(), preview=True)` (or equivalent
  empty recipe) and after via `renderer.render(pixels, recipe, preview=True)`.
- Converts float32 RGB `[0, 1]` → contiguous uint8 → `QImage(Format_RGB888).copy()` →
  `QPixmap` entirely on the worker thread.
- **Threading:** `Renderer` is not thread-safe. Only `RenderPreviewJob.run` calls
  `render` / `clear`. The UI thread never touches the renderer. At most one render
  job runs at a time (skip or queue; bump `generation` and ignore stale finishes if a
  newer job was started after the previous finished). On new load, start a job that
  `clear()`s then renders for the new `ImageData`.
- MainWindow ignores results whose `generation` ≠ current counter (drop stale).
- Load/save busy flag still disables Open/Save; render overlap uses generation drops,
  not a permanent Open block.
- Until 1.6, `MainWindow` keeps an empty `Recipe`; before and after match visually,
  but the path is exercised and tests can pass distinct pixmaps into `Canvas` directly.

## MainWindow changes

- Replace `ImageView` with `Canvas`.
- Add View toolbar actions: Fit, 100%.
- Add View menu with the same actions + shortcuts.
- After successful load: store `ImageData`, `renderer.clear()`, bump generation, start
  `RenderPreviewJob`.
- `set_image` for tests: either set pixels and kick a job, or accept prebuilt pixmaps
  via canvas for unit tests that skip the pool.
- Delete `image_view.py`; update imports/tests.

## Testing

`tests/ui/test_canvas.py` (pytest-qt):

- Fit then 100%: large pixmap in small view → fit scale ≠ 1; `zoom_100()` → scale ≈ 1.
- Zoom-to-cursor: wheel event changes scale; scene point under cursor stays roughly stable.
- Before/after: distinct pixmaps; press `\` → item shows before; release → after;
  transform unchanged.

`tests/ui/test_render_preview_job.py` (or co-located):

- Empty recipe job emits two same-size `QPixmap`s via `qtbot.waitSignal`.

Update `tests/ui/test_main_window_io.py` for `Canvas` (no `QLabel.pixmap()`).

## Phase 1 exit gate contribution

Canvas enables lag-free preview display of ~1600 px long-edge renders and instant
before/after swap. Slider debounce + recipe updates (1.6) and history (1.7) build on
this surface; export-matches-preview remains a pipeline/export concern once recipe
is applied on save.
