"""Exposure adjustment in EV stops."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip01
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (Param(name="ev", min=-3, max=3, default=0, step=0.1, label="Brightness"),)


def exposure(
    img: npt.NDArray[np.float32],
    *,
    ev: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Multiply by ``2**ev``. Default ``ev=0`` is a no-op."""
    if ev == 0.0:
        return img.copy()
    return clip01(img * np.float32(2.0**ev))


def register() -> None:
    register_op("exposure", params=_PARAMS)(exposure)


register()
