"""Editor session: recipe state, debounce, and preview scheduling."""

from PySide6.QtCore import QObject, QThreadPool, QTimer, Signal
from PySide6.QtGui import QPixmap

from photoai.core.image_io import ImageData
from photoai.core.ops import BUILTIN_OP_NAMES, ensure_ops_registered
from photoai.core.pipeline import Renderer
from photoai.core.recipe import Recipe, Step
from photoai.core.registry import get, validate_recipe
from photoai.log import get_logger
from photoai.ui.workers import RenderPreviewJob

_DEBOUNCE_MS = 50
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
    recipe_changed = Signal(object)  # Recipe
    error = Signal(str)

    def __init__(self, pool: QThreadPool | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = pool if pool is not None else QThreadPool.globalInstance()
        self._recipe = _seeded_recipe()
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

    @property
    def recipe(self) -> Recipe:
        """Current recipe (seeded with one step per builtin op)."""
        return self._recipe

    def set_source(self, image: ImageData | None) -> None:
        """Bind the source image; schedule a preview when non-None."""
        self._source = image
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
        self._debounce.start()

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

        self._recipe = validate_recipe(Recipe(steps=steps))
        logger.debug("Param %s.%s=%s", op, name, clamped)
        self.recipe_changed.emit(self._recipe)
        self._debounce.start()

    def reset_param(self, op: str, name: str) -> None:
        """Reset one param to its registry default."""
        registered = get(op)
        for param in registered.params:
            if param.name == name:
                self.set_param(op, name, param.default)
                return
        msg = f"Unknown param '{name}' for op '{op}'"
        raise KeyError(msg)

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
        elif isinstance(before, QPixmap) and isinstance(after, QPixmap):
            logger.info(
                "Preview ready generation=%d size=%sx%s",
                generation,
                after.width(),
                after.height(),
            )
            self.preview_ready.emit(before, after)

        if pending:
            self._render_preview()

    def _on_preview_error(self, message: str, job: RenderPreviewJob) -> None:
        self._inflight.discard(job)
        self._render_running = False
        pending = self._pending_render
        self._pending_render = False
        logger.error("Preview job failed: %s", message)
        self.error.emit(message)
        if pending:
            self._render_preview()
