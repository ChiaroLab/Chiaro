"""Recipe renderer with cached downscaled preview and per-step results."""

import os
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from typing import Final

import cv2
import numpy as np
import numpy.typing as npt

from photoai.config import DEFAULT_PREVIEW_LONG_EDGE, get_config
from photoai.core.recipe import Recipe, Step
from photoai.core.registry import get, validate_recipe
from photoai.log import get_logger

# Re-export default for tests / docs; runtime uses get_config().
PREVIEW_LONG_EDGE = DEFAULT_PREVIEW_LONG_EDGE

logger = get_logger(__name__)

# Small enough for a strip and its temporary arrays to stay in the CPU cache.
_STRIP_PIXELS: Final = 65_536
# Leaves cores free, so the window stays responsive during an export.
_MAX_STRIP_THREADS: Final = 4

Fingerprint = tuple[str, bool, tuple[tuple[str, float], ...]]


def downscale_for_preview(
    img: npt.NDArray[np.float32], long_edge: int | None = None
) -> npt.NDArray[np.float32]:
    """Return a float32 RGB copy with long edge at most ``long_edge``.

    Without ``long_edge``, the configured preview size applies.
    """
    if img.ndim != 3 or img.shape[2] != 3:
        msg = f"Expected HxWx3 RGB array, got shape {img.shape}"
        raise ValueError(msg)

    if long_edge is None:
        long_edge = get_config().pipeline.preview_long_edge
    height, width = img.shape[:2]
    if max(height, width) <= long_edge:
        return np.array(img, dtype=np.float32, copy=True)

    scale = long_edge / float(max(height, width))
    new_w = max(1, int(round(width * scale)))
    new_h = max(1, int(round(height * scale)))
    resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return np.asarray(resized, dtype=np.float32)


def _fingerprint(step: Step) -> Fingerprint:
    params = tuple(sorted((k, float(v)) for k, v in step.params.items()))
    return (step.op, step.enabled, params)


def _apply_step(
    img: npt.NDArray[np.float32],
    step: Step,
    scale: float = 1.0,
) -> npt.NDArray[np.float32]:
    """Apply ``step``; ``scale`` is the size of ``img`` relative to the full photo."""
    if not step.enabled:
        return img
    registered = get(step.op)
    pixel_lengths = {p.name for p in registered.params if p.is_pixel_length}
    params = {
        name: value * scale if name in pixel_lengths else value
        for name, value in step.params.items()
    }
    return registered.func(img, **params)


def _changes_pixels(step: Step) -> bool:
    """Return False for steps that are off or, being at their defaults, do nothing."""
    defaults = {param.name: param.default for param in get(step.op).params}
    return step.enabled and step.params != defaults


def _apply_in_strips(
    img: npt.NDArray[np.float32], steps: Sequence[Step]
) -> npt.NDArray[np.float32]:
    """Apply per-pixel ``steps`` to one strip of rows at a time, several strips in parallel."""
    height, width = img.shape[:2]
    rows = max(1, _STRIP_PIXELS // width)
    out = np.empty_like(img)

    def render_strip(top: int) -> None:
        strip = img[top : top + rows]
        for step in steps:
            strip = _apply_step(strip, step)
        out[top : top + rows] = strip

    with ThreadPoolExecutor(min(_MAX_STRIP_THREADS, os.cpu_count() or 1)) as pool:
        # Reading the results raises any error from the threads.
        list(pool.map(render_strip, range(0, height, rows)))
    return out


def _clipped_copy(img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Return a copy limited to [0, 1]; ops may leave recoverable values above 1."""
    return np.clip(img, 0.0, 1.0).astype(np.float32, copy=False)


class Renderer:
    """Applies recipe steps; caches preview base and per-step preview results."""

    def __init__(self) -> None:
        self._source: npt.NDArray[np.float32] | None = None
        self._preview_base: npt.NDArray[np.float32] | None = None
        self._preview_scale = 1.0
        self._fingerprints: list[Fingerprint] = []
        self._results: list[npt.NDArray[np.float32]] = []

    def clear(self) -> None:
        """Drop source binding, preview base, and step caches."""
        self._source = None
        self._preview_base = None
        self._fingerprints.clear()
        self._results.clear()

    def render(
        self,
        img: npt.NDArray[np.float32],
        recipe: Recipe,
        *,
        preview: bool = True,
    ) -> npt.NDArray[np.float32]:
        """Apply enabled steps of ``recipe`` in order and clip the result to [0, 1].

        When ``preview`` is True, operate on a cached downscaled copy (long edge
        ~1600 px) and reuse per-step results until the first changed step.
        When ``preview`` is False, run end-to-end on full-resolution ``img``.
        """
        recipe = validate_recipe(recipe)

        if not preview:
            return self._render_full(img, recipe)

        return self._render_preview(img, recipe)

    def preview_base(self, img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
        """Return a copy of the unedited preview of ``img``, keeping cached step results."""
        self._bind_preview_source(img)
        assert self._preview_base is not None
        return self._preview_base.copy()

    def _render_full(
        self,
        img: npt.NDArray[np.float32],
        recipe: Recipe,
    ) -> npt.NDArray[np.float32]:
        out: npt.NDArray[np.float32] = img
        active_steps = [step for step in recipe.steps if _changes_pixels(step)]
        for per_pixel, group in groupby(active_steps, key=lambda step: get(step.op).per_pixel):
            if per_pixel:
                out = _apply_in_strips(out, list(group))
            else:
                for step in group:
                    out = _apply_step(out, step)
        if out is img:
            return _clipped_copy(img)
        return np.clip(out, 0.0, 1.0, out=out)

    def _bind_preview_source(self, img: npt.NDArray[np.float32]) -> None:
        if self._source is img:
            return
        self._source = img
        self._preview_base = downscale_for_preview(img)
        self._preview_scale = max(self._preview_base.shape[:2]) / max(img.shape[:2])
        self._fingerprints.clear()
        self._results.clear()
        logger.debug(
            "Bound new preview source shape=%s -> %s",
            img.shape,
            self._preview_base.shape,
        )

    def _reusable_prefix_length(self, fingerprints: list[Fingerprint]) -> int:
        """Count leading steps whose cached results still match ``fingerprints``."""
        start = 0
        limit = min(len(fingerprints), len(self._fingerprints))
        while start < limit and fingerprints[start] == self._fingerprints[start]:
            start += 1
        return start

    def _render_preview(
        self,
        img: npt.NDArray[np.float32],
        recipe: Recipe,
    ) -> npt.NDArray[np.float32]:
        self._bind_preview_source(img)
        assert self._preview_base is not None
        fingerprints = [_fingerprint(step) for step in recipe.steps]
        start = self._reusable_prefix_length(fingerprints)

        if start < len(self._fingerprints):
            del self._fingerprints[start:]
            del self._results[start:]

        if start == 0:
            current: npt.NDArray[np.float32] = self._preview_base
        else:
            current = self._results[start - 1]

        for index in range(start, len(recipe.steps)):
            step = recipe.steps[index]
            if _changes_pixels(step):
                current = _apply_step(current, step, self._preview_scale)
            self._fingerprints.append(fingerprints[index])
            self._results.append(current)

        return _clipped_copy(current)
