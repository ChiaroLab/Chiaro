"""Highlight recovery / boost with a soft bright-luma mask."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip_negative, compress_highlights, luma, soft_highlight_mask
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (Param(name="amount", min=-100, max=100, default=0, step=1, label="Highlights"),)
_MIN_LUMA = 1e-6  # avoids dividing by zero on black pixels


def highlights(
    img: npt.NDArray[np.float32],
    *,
    amount: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Compress (negative) or expand (positive) bright regions."""
    if amount == 0.0:
        return img.copy()
    strength = abs(float(amount)) / 100.0
    y = luma(img)
    if amount < 0:
        gain = np.divide(
            compress_highlights(y, strength), y, out=np.ones_like(y), where=y > _MIN_LUMA
        )
        return img * gain[..., None]
    mask = soft_highlight_mask(y)[..., None]
    return clip_negative(img + (img - 0.5) * strength * mask)


def register() -> None:
    register_op("highlights", params=_PARAMS, per_pixel=True)(highlights)


register()
