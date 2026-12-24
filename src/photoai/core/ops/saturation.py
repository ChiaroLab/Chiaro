"""Uniform saturation (chroma) adjustment."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip_negative, luma
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (Param(name="amount", min=-100, max=100, default=0, step=1, label="Saturation"),)


def saturation(
    img: npt.NDArray[np.float32],
    *,
    amount: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Scale chroma uniformly around luminance. Default is a no-op."""
    if amount == 0.0:
        return img.copy()
    y = luma(img)[..., None]
    factor = 1.0 + float(amount) / 100.0
    return clip_negative(y + (img - y) * factor)


def register() -> None:
    register_op("saturation", params=_PARAMS, per_pixel=True)(saturation)


register()
