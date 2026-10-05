"""Image operations package — importing registers all ops."""

from collections.abc import Callable
from typing import Final

from photoai.core.ops.catalog import OpCatalogEntry, beginner_catalog
from photoai.core.ops.contrast import contrast
from photoai.core.ops.contrast import register as register_contrast
from photoai.core.ops.crop import crop
from photoai.core.ops.crop import register as register_crop
from photoai.core.ops.exposure import exposure
from photoai.core.ops.exposure import register as register_exposure
from photoai.core.ops.highlights import highlights
from photoai.core.ops.highlights import register as register_highlights
from photoai.core.ops.rotate import register as register_rotate
from photoai.core.ops.rotate import rotate
from photoai.core.ops.saturation import register as register_saturation
from photoai.core.ops.saturation import saturation
from photoai.core.ops.shadows import register as register_shadows
from photoai.core.ops.shadows import shadows
from photoai.core.ops.sharpen import register as register_sharpen
from photoai.core.ops.sharpen import sharpen
from photoai.core.ops.vibrance import register as register_vibrance
from photoai.core.ops.vibrance import vibrance
from photoai.core.ops.white_balance import register as register_white_balance
from photoai.core.ops.white_balance import white_balance
from photoai.core.registry import clear_registry, names

_REGISTER_FNS: Final[tuple[Callable[[], None], ...]] = (
    register_exposure,
    register_contrast,
    register_highlights,
    register_shadows,
    register_white_balance,
    register_saturation,
    register_vibrance,
    register_sharpen,
    register_rotate,
    register_crop,
)

_EXPECTED: Final[frozenset[str]] = frozenset(
    {
        "exposure",
        "contrast",
        "highlights",
        "shadows",
        "white_balance",
        "saturation",
        "vibrance",
        "sharpen",
        "rotate",
        "crop",
    }
)


def ensure_ops_registered() -> None:
    """Register builtin ops after ``clear_registry()`` (no module reload)."""
    if _EXPECTED <= set(names()):
        return
    clear_registry()
    for register_fn in _REGISTER_FNS:
        register_fn()


__all__ = [
    "OpCatalogEntry",
    "beginner_catalog",
    "contrast",
    "crop",
    "ensure_ops_registered",
    "exposure",
    "highlights",
    "rotate",
    "saturation",
    "shadows",
    "sharpen",
    "vibrance",
    "white_balance",
]
