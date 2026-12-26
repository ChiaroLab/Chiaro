"""Editor session: recipe state, debounce, and preview scheduling."""

from collections.abc import Generator, Sequence
from contextlib import contextmanager

import shiboken6
from PySide6.QtCore import QObject, QThreadPool, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap

from photoai.core.history import History
from photoai.core.image_io import ImageData
from photoai.core.ops import BUILTIN_OP_NAMES, ensure_ops_registered
from photoai.core.pipeline import Renderer
from photoai.core.recipe import Recipe, Step
from photoai.core.registry import get, validate_recipe
from photoai.log import get_logger
from photoai.ui.workers import RenderFullJob, RenderPreviewJob

_DEBOUNCE_MS = 50
# Long enough that a pause within a slider drag rarely starts a full-size render.
_FULL_DELAY_MS = 300
logger = get_logger(__name__)


def _seeded_recipe() -> Recipe:
    ensure_ops_registered()
    steps: list[Step] = []
    for op_name in BUILTIN_OP_NAMES:
        registered = get(op_name)
        params = {p.name: p.default for p in registered.params}
        steps.append(Step(op=op_name, params=params, source="user"))
    return validate_recipe(Recipe(steps=steps))


class EditorSession(QObject):
    """Owns the current recipe and schedules debounced preview renders."""

    preview_ready = Signal(object, object)  # before QPixmap, after QPixmap
    full_ready = Signal(object, object)  # before QPixmap, after QPixmap, at full size
    recipe_changed = Signal(object)  # Recipe
    history_changed = Signal(bool, bool)  # can_undo, can_redo
    error = Signal(str)

    def __init__(self, pool: QThreadPool | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = pool if pool is not None else QThreadPool.globalInstance()
        self._recipe = _seeded_recipe()
        self._history = History(self._recipe)
        self._open_groups = 0
        self._source: ImageData | None = None
        self._renderer = Renderer()
        self._generation = 0
        self._render_running = False
        self._pending_render = False
        self._clear_next = False
        # Keep strong refs until signals fire — QRunnable autoDelete otherwise
        # frees the job (and its signals) before queued slots run.
        self._inflight: set[RenderPreviewJob] = set()
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(_DEBOUNCE_MS)
        self._debounce.timeout.connect(self._render_preview)

        self._full_wanted = False
        self._full_version = 0  # changes whenever a running full-size render becomes outdated
        self._full_running = False
        self._full_pending = False
        self._full_before: QPixmap | None = None
        self._full_inflight: set[RenderFullJob] = set()
        self._full_delay = QTimer(self)
        self._full_delay.setSingleShot(True)
        self._full_delay.setInterval(_FULL_DELAY_MS)
        self._full_delay.timeout.connect(self._render_full)

    @property
    def recipe(self) -> Recipe:
        """Current recipe (seeded with one step per builtin op)."""
        return self._recipe

    @property
    def can_undo(self) -> bool:
        return self._history.can_undo

    @property
    def can_redo(self) -> bool:
        return self._history.can_redo

    def set_source(self, image: ImageData | None) -> None:
        """Bind the source image; schedule a preview when non-None."""
        self._source = image
        self._invalidate_full()
        self._full_before = None
        self._generation += 1
        self._clear_next = True
        if image is None:
            logger.info("Source cleared (generation=%d)", self._generation)
            return
        logger.info(
            "Source set shape=%s dtype=%s generation=%d",
            image.pixels.shape,
            image.pixels.dtype,
            self._generation,
        )
        self._schedule_preview()

    def set_full_detail(self, wanted: bool) -> None:
        """Start or stop following each preview with full-size images (``full_ready``)."""
        self._full_wanted = wanted
        if wanted:
            self._full_delay.start()
            return
        self._invalidate_full()
        self._full_before = None

    def set_param(self, op: str, name: str, value: float) -> None:
        """Update one param on the matching step and debounce preview."""
        registered = get(op)
        schema = {p.name: p for p in registered.params}
        if name not in schema:
            msg = f"Unknown param '{name}' for op '{op}'"
            raise KeyError(msg)
        param = schema[name]
        clamped = min(param.max, max(param.min, float(value)))

        steps: list[Step] = []
        found = False
        for step in self._recipe.steps:
            if step.op == op:
                found = True
                new_params = dict(step.params)
                new_params[name] = clamped
                steps.append(step.model_copy(update={"params": new_params}))
            else:
                steps.append(step)
        if not found:
            msg = f"Op '{op}' not in recipe"
            raise KeyError(msg)

        logger.debug("Param %s.%s=%s", op, name, clamped)
        self._change_steps(steps)

    def replace_steps(self, replacements: Sequence[Step]) -> None:
        """Replace the steps of the same ops, as one undo step, and debounce preview."""
        by_op = {step.op: step for step in replacements}
        missing = set(by_op) - {step.op for step in self._recipe.steps}
        if missing:
            msg = f"Ops not in recipe: {', '.join(sorted(missing))}"
            raise KeyError(msg)
        self._change_steps([by_op.get(step.op, step) for step in self._recipe.steps])

    def _change_steps(self, steps: list[Step]) -> None:
        self._recipe = validate_recipe(Recipe(steps=steps))
        self.recipe_changed.emit(self._recipe)
        self._schedule_preview()
        if self._open_groups == 0:
            self._commit_to_history()

    def begin_edit(self) -> None:
        """Open an edit group: changes until the matching ``end_edit`` form one undo step."""
        self._open_groups += 1

    def end_edit(self) -> None:
        """Close an edit group; the outermost close records one undo step."""
        if self._open_groups == 0:
            msg = "end_edit() without a matching begin_edit()"
            raise RuntimeError(msg)
        self._open_groups -= 1
        if self._open_groups == 0:
            self._commit_to_history()

    @contextmanager
    def edit_group(self) -> Generator[None]:
        """Group the changes made inside the ``with`` block into one undo step."""
        self.begin_edit()
        try:
            yield
        finally:
            self.end_edit()

    def undo(self) -> None:
        """Restore the previous recipe, if any."""
        self._restore(self._history.undo())

    def redo(self) -> None:
        """Re-apply the recipe that was undone, if any."""
        self._restore(self._history.redo())

    def set_recipe(self, recipe: Recipe) -> None:
        """Replace the whole recipe (e.g. from a saved sidecar); undo starts over."""
        self._recipe = validate_recipe(recipe)
        self.recipe_changed.emit(self._recipe)
        self._schedule_preview()
        self.reset_history()

    def reset_recipe(self) -> None:
        """Replace the recipe with the unedited defaults; undo starts over."""
        self.set_recipe(_seeded_recipe())

    def reset_history(self) -> None:
        """Make the current recipe the oldest undo state."""
        self._history.reset(self._recipe)
        self._emit_history_changed()

    def _commit_to_history(self) -> None:
        self._history.commit(self._recipe)
        self._emit_history_changed()

    def _restore(self, recipe: Recipe | None) -> None:
        if recipe is None:
            return
        self._recipe = recipe
        self.recipe_changed.emit(self._recipe)
        self._schedule_preview()
        self._emit_history_changed()

    def _emit_history_changed(self) -> None:
        self.history_changed.emit(self._history.can_undo, self._history.can_redo)

    def _schedule_preview(self) -> None:
        self._invalidate_full()
        self._debounce.start()

    def _invalidate_full(self) -> None:
        self._full_version += 1
        self._full_delay.stop()

    def _render_preview(self) -> None:
        if self._source is None:
            logger.debug("Preview skipped: no source")
            return
        if self._render_running:
            self._pending_render = True
            logger.debug("Preview deferred (job already running)")
            return

        self._generation += 1
        generation = self._generation
        clear_first = self._clear_next
        self._clear_next = False
        job = RenderPreviewJob(
            self._source,
            self._recipe,
            self._renderer,
            generation=generation,
            clear_first=clear_first,
        )
        self._inflight.add(job)
        self._render_running = True
        logger.info(
            "Starting preview job generation=%d shape=%s steps=%d clear=%s",
            generation,
            self._source.pixels.shape,
            len(self._recipe.steps),
            clear_first,
        )
        job.signals.finished.connect(
            lambda gen, before, after, j=job: self._on_preview_finished(gen, before, after, j)
        )
        job.signals.error.connect(lambda message, j=job: self._on_preview_error(message, j))
        self._pool.start(job)

    def _on_preview_finished(
        self,
        generation: int,
        before: object,
        after: object,
        job: RenderPreviewJob,
    ) -> None:
        if not shiboken6.isValid(self):
            return  # the window closed while this preview was rendering
        self._inflight.discard(job)
        self._render_running = False
        pending = self._pending_render
        self._pending_render = False

        if generation != self._generation:
            logger.debug(
                "Discarding stale preview generation=%d current=%d",
                generation,
                self._generation,
            )
        elif isinstance(before, QImage) and isinstance(after, QImage):
            logger.info(
                "Preview ready generation=%d size=%sx%s",
                generation,
                after.width(),
                after.height(),
            )
            # Qt allows pixmaps only on the main thread, so the worker sends images.
            self.preview_ready.emit(QPixmap.fromImage(before), QPixmap.fromImage(after))
            if self._full_wanted:
                # A preview replaces the full-size images, so they always come after it.
                self._full_delay.start()

        if pending:
            self._render_preview()

    def _on_preview_error(self, message: str, job: RenderPreviewJob) -> None:
        if not shiboken6.isValid(self):
            return  # the window closed while this preview was rendering
        self._inflight.discard(job)
        self._render_running = False
        pending = self._pending_render
        self._pending_render = False
        logger.error("Preview job failed: %s", message)
        self.error.emit(message)
        if pending:
            self._render_preview()

    def _render_full(self) -> None:
        if self._source is None or not self._full_wanted:
            return
        if self._full_running:
            self._full_pending = True
            return
        self._full_running = True
        job = RenderFullJob(
            self._source,
            self._recipe,
            version=self._full_version,
            include_before=self._full_before is None,
        )
        self._full_inflight.add(job)
        job.signals.finished.connect(
            lambda version, before, after, j=job: self._on_full_finished(before, after, j)
        )
        job.signals.error.connect(lambda message, j=job: self._on_full_error(message, j))
        self._pool.start(job)

    def _on_full_finished(self, before: object, after: object, job: RenderFullJob) -> None:
        if not shiboken6.isValid(self):
            return  # the window closed while this photo was rendering
        if self._finish_full(job) and isinstance(after, QImage):
            if isinstance(before, QImage):
                self._full_before = QPixmap.fromImage(before)
            self.full_ready.emit(self._full_before, QPixmap.fromImage(after))

    def _on_full_error(self, message: str, job: RenderFullJob) -> None:
        if not shiboken6.isValid(self):
            return  # the window closed while this photo was rendering
        if self._finish_full(job):
            logger.error("Full-size render failed: %s", message)
            self.error.emit(message)

    def _finish_full(self, job: RenderFullJob) -> bool:
        """Finish ``job``; return whether its result is up to date, else start any newer one."""
        self._full_inflight.discard(job)
        self._full_running = False
        pending = self._full_pending
        self._full_pending = False
        if job.version == self._full_version:
            return True
        if pending:
            self._render_full()
        return False
