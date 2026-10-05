"""Global contrast via a soft S-curve around mid-gray."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip01
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (Param(name="amount", min=-100, max=100, default=0, step=1, label="Contrast"),)


def contrast(
    img: npt.NDArray[np.float32],
    *,
    amount: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Apply a smooth contrast curve. Default ``amount=0`` is a no-op."""
    if amount == 0.0:
        return img.copy()
    strength = float(amount) / 100.0
    k = strength * 0.8
    return clip01((img - 0.5) * (1.0 + k) + 0.5)


def register() -> None:
    register_op("contrast", params=_PARAMS)(contrast)


register()
