"""Global contrast via a soft S-curve around mid-gray."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip_negative
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_MAX_CURVE_STRENGTH = 0.8  # curve strength k at amount=100
_MID_GRAY = 0.5

_PARAMS = (Param(name="amount", min=-100, max=100, default=0, step=1, label="Contrast"),)


def contrast(
    img: npt.NDArray[np.float32],
    *,
    amount: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Apply a smooth contrast curve. Default ``amount=0`` is a no-op."""
    if amount == 0.0:
        return img.copy()
    k = (float(amount) / 100.0) * _MAX_CURVE_STRENGTH
    mid = img - _MID_GRAY
    return clip_negative(_MID_GRAY + mid * (1.0 + k) / (1.0 + abs(k) * 2.0 * np.abs(mid)))


def register() -> None:
    register_op("contrast", params=_PARAMS, per_pixel=True)(contrast)


register()
