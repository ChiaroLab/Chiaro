"""Normalized crop (fractions of width/height)."""

import numpy as np
import numpy.typing as npt

from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (
    Param(name="left", min=0, max=1, default=0, step=0.01, label="Crop Left"),
    Param(name="top", min=0, max=1, default=0, step=0.01, label="Crop Top"),
    Param(name="right", min=0, max=1, default=1, step=0.01, label="Crop Right"),
    Param(name="bottom", min=0, max=1, default=1, step=0.01, label="Crop Bottom"),
)


def crop(
    img: npt.NDArray[np.float32],
    *,
    left: float = 0.0,
    top: float = 0.0,
    right: float = 1.0,
    bottom: float = 1.0,
) -> npt.NDArray[np.float32]:
    """Crop to a normalized rect. Defaults keep the full frame (no-op)."""
    if left == 0.0 and top == 0.0 and right == 1.0 and bottom == 1.0:
        return img.copy()

    h, w = img.shape[:2]
    left_frac = float(np.clip(left, 0.0, 1.0))
    top_frac = float(np.clip(top, 0.0, 1.0))
    right_frac = float(np.clip(right, 0.0, 1.0))
    bottom_frac = float(np.clip(bottom, 0.0, 1.0))
    if left_frac > right_frac:
        left_frac, right_frac = right_frac, left_frac
    if top_frac > bottom_frac:
        top_frac, bottom_frac = bottom_frac, top_frac

    x0 = int(round(left_frac * w))
    x1 = int(round(right_frac * w))
    y0 = int(round(top_frac * h))
    y1 = int(round(bottom_frac * h))

    x0 = min(max(x0, 0), w - 1)
    y0 = min(max(y0, 0), h - 1)
    x1 = min(max(x1, x0 + 1), w)
    y1 = min(max(y1, y0 + 1), h)

    return img[y0:y1, x0:x1].copy()


def register() -> None:
    register_op("crop", params=_PARAMS)(crop)


register()
