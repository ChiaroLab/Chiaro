"""Highlight recovery / boost with a soft bright-luma mask."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip01, luma, soft_highlight_mask
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (Param(name="amount", min=-100, max=100, default=0, step=1, label="Highlights"),)


def highlights(
    img: npt.NDArray[np.float32],
    *,
    amount: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Compress (negative) or expand (positive) bright regions."""
    if amount == 0.0:
        return img.copy()
    mask = soft_highlight_mask(luma(img))[..., None]
    t = float(amount) / 100.0
    adjusted = img + (0.5 - img) * (-t) * mask
    return clip01(adjusted.astype(np.float32))


def register() -> None:
    register_op("highlights", params=_PARAMS)(highlights)


register()
