"""Editor session: recipe state, debounce, and preview scheduling."""

import numpy as np
from PySide6.QtCore import QObject, QThreadPool, QTimer, Signal

from photoai.core.image_io import ImageData
from photoai.core.ops import BUILTIN_OP_NAMES, ensure_ops_registered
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

    preview_ready = Signal(object)  # npt.NDArray[np.float32]
    recipe_changed = Signal(object)  # Recipe
    error = Signal(str)

    def __init__(self, pool: QThreadPool | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = pool if pool is not None else QThreadPool.globalInstance()
        self._recipe = _seeded_recipe()
        self._source: ImageData | None = None
        self._generation = 0
        # Keep strong refs until signals fire — QRunnable autoDelete otherwise
        # frees the job (and its PreviewSignals) before queued slots run.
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
        self._generation += 1
        generation = self._generation
        pixels = np.array(self._source.pixels, dtype=np.float32, copy=True)
        job = RenderPreviewJob(pixels, self._recipe)
        self._inflight.add(job)
        logger.info(
            "Starting preview job generation=%d inflight=%d shape=%s steps=%d",
            generation,
            len(self._inflight),
            pixels.shape,
            len(self._recipe.steps),
        )
        job.signals.finished.connect(
            lambda result, gen=generation, j=job: self._on_preview_finished(result, gen, j)
        )
        job.signals.error.connect(lambda message, j=job: self._on_preview_error(message, j))
        self._pool.start(job)

    def _on_preview_finished(
        self,
        result: object,
        generation: int,
        job: RenderPreviewJob,
    ) -> None:
        self._inflight.discard(job)
        if generation != self._generation:
            logger.debug(
                "Discarding stale preview generation=%d current=%d",
                generation,
                self._generation,
            )
            return
        shape = getattr(result, "shape", None)
        logger.info("Preview ready generation=%d shape=%s", generation, shape)
        self.preview_ready.emit(result)

    def _on_preview_error(self, message: str, job: RenderPreviewJob) -> None:
        self._inflight.discard(job)
        logger.error("Preview job failed: %s", message)
        self.error.emit(message)
