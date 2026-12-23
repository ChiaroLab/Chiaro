"""White balance via temperature (warm/cool) and tint (magenta/green)."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip_negative, luma
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (
    Param(name="temperature", min=-100, max=100, default=0, step=1, label="Warmth"),
    Param(name="tint", min=-100, max=100, default=0, step=1, label="Tint"),
)


def white_balance(
    img: npt.NDArray[np.float32],
    *,
    temperature: float = 0.0,
    tint: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Apply RGB gains for warmth and tint; preserve mid luminance."""
    if temperature == 0.0 and tint == 0.0:
        return img.copy()

    temp = float(temperature) / 100.0
    tn = float(tint) / 100.0
    gains = np.array(
        [
            1.0 + 0.25 * temp + 0.1 * tn,
            1.0 - 0.1 * tn,
            1.0 - 0.25 * temp + 0.1 * tn,
        ],
        dtype=np.float32,
    )
    out = img * gains
    y0 = luma(img)
    y1 = luma(out)
    scale = np.divide(y0, y1, out=np.ones_like(y0), where=y1 > 1e-6)[..., None]
    return clip_negative(out * scale.astype(np.float32))


def register() -> None:
    register_op("white_balance", params=_PARAMS, per_pixel=True)(white_balance)


register()
