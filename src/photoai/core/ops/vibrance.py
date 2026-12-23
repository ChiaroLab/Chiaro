"""Vibrance: saturation biased toward low-chroma pixels."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip_negative, luma
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (Param(name="amount", min=-100, max=100, default=0, step=1, label="Vibrance"),)


def vibrance(
    img: npt.NDArray[np.float32],
    *,
    amount: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Boost low-saturation colors more than already vivid ones."""
    if amount == 0.0:
        return img.copy()
    y = luma(img)[..., None]
    chroma = np.sqrt(((img - y) ** 2).sum(axis=-1, keepdims=True)).astype(np.float32)
    sat = np.clip(chroma / 0.5, 0.0, 1.0)
    weight = (1.0 - sat) ** 1.2
    factor = 1.0 + (float(amount) / 100.0) * weight
    return clip_negative(y + (img - y) * factor)


def register() -> None:
    register_op("vibrance", params=_PARAMS)(vibrance)


register()
