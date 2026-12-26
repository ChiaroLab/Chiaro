"""Shadow lift / crush with a soft dark-luma mask."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip_negative, luma, soft_shadow_mask
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (Param(name="amount", min=-100, max=100, default=0, step=1, label="Shadows"),)


def shadows(
    img: npt.NDArray[np.float32],
    *,
    amount: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Lift (positive) or crush (negative) dark regions."""
    if amount == 0.0:
        return img.copy()
    mask = soft_shadow_mask(luma(img))[..., None]
    t = float(amount) / 100.0
    adjusted = img + (0.5 - img) * t * mask
    return clip_negative(adjusted.astype(np.float32))


def register() -> None:
    register_op("shadows", params=_PARAMS, per_pixel=True)(shadows)


register()
