"""Image operations package — importing registers all ops."""

from collections.abc import Callable
from typing import Final

from photoai.core.ops.catalog import OpCatalogEntry, beginner_catalog
from photoai.core.registry import names

from . import contrast as contrast_mod
from . import crop as crop_mod
from . import exposure as exposure_mod
from . import highlights as highlights_mod
from . import rotate as rotate_mod
from . import saturation as saturation_mod
from . import shadows as shadows_mod
from . import sharpen as sharpen_mod
from . import vibrance as vibrance_mod
from . import white_balance as white_balance_mod

contrast = contrast_mod.contrast
crop = crop_mod.crop
exposure = exposure_mod.exposure
highlights = highlights_mod.highlights
rotate = rotate_mod.rotate
saturation = saturation_mod.saturation
shadows = shadows_mod.shadows
sharpen = sharpen_mod.sharpen
vibrance = vibrance_mod.vibrance
white_balance = white_balance_mod.white_balance

_BUILTIN_OPS: Final[tuple[tuple[str, Callable[[], None]], ...]] = (
    ("exposure", exposure_mod.register),
    ("contrast", contrast_mod.register),
    ("highlights", highlights_mod.register),
    ("shadows", shadows_mod.register),
    ("white_balance", white_balance_mod.register),
    ("saturation", saturation_mod.register),
    ("vibrance", vibrance_mod.register),
    ("sharpen", sharpen_mod.register),
    ("rotate", rotate_mod.register),
    ("crop", crop_mod.register),
)

BUILTIN_OP_NAMES: Final[tuple[str, ...]] = tuple(name for name, _ in _BUILTIN_OPS)


def ensure_ops_registered() -> None:
    """Register any missing builtin ops without clearing the registry.

    Intended for tests after ``clear_registry()``; does not reload modules.
    """
    present = set(names())
    for name, register_fn in _BUILTIN_OPS:
        if name not in present:
            register_fn()


__all__ = [
    "BUILTIN_OP_NAMES",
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
