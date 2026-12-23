"""Recipe sidecar file stored next to the photo (``photo.jpg.photoai.json``)."""

import tempfile
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ValidationError

from photoai.core.ops import BUILTIN_OP_NAMES, ensure_ops_registered
from photoai.core.recipe import Recipe, Step
from photoai.core.registry import validate_recipe
from photoai.exceptions import SidecarError, UnknownOpError, UnknownParamError
from photoai.log import get_logger

SIDECAR_VERSION: Final = 1
_SUFFIX: Final = ".photoai.json"
logger = get_logger(__name__)


class _SidecarFile(BaseModel):
    version: int
    recipe: Recipe


def sidecar_path(image_path: Path) -> Path:
    """Return where the recipe of ``image_path`` is stored."""
    return image_path.with_name(image_path.name + _SUFFIX)


def save_recipe(image_path: Path, recipe: Recipe) -> Path:
    """Write the recipe next to the photo atomically and return the sidecar path."""
    target = sidecar_path(image_path)
    payload = _SidecarFile(version=SIDECAR_VERSION, recipe=recipe).model_dump_json(indent=2)
    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=target.parent, suffix=".tmp", delete=False
        ) as temp_file:
            temp_name = temp_file.name
            temp_file.write(payload)
        Path(temp_name).replace(target)
    except OSError as exc:
        if temp_name is not None:
            Path(temp_name).unlink(missing_ok=True)
        msg = f"Cannot write {target}: {exc}"
        raise SidecarError(msg) from exc
    logger.info("Saved recipe sidecar %s", target.name)
    return target


def load_recipe(image_path: Path) -> Recipe | None:
    """Read the saved recipe, with one step per builtin op; ``None`` when no sidecar exists."""
    source = sidecar_path(image_path)
    try:
        text = source.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"Cannot read {source}: {exc}"
        raise SidecarError(msg) from exc

    try:
        parsed = _SidecarFile.model_validate_json(text)
        if parsed.version != SIDECAR_VERSION:
            msg = f"Unsupported sidecar version {parsed.version} in {source}"
            raise SidecarError(msg)
        ensure_ops_registered()
        recipe = validate_recipe(parsed.recipe)
    except (ValidationError, UnknownOpError, UnknownParamError) as exc:
        msg = f"Invalid recipe sidecar {source}: {exc}"
        raise SidecarError(msg) from exc

    steps_by_op = {step.op: step for step in recipe.steps}
    if len(steps_by_op) < len(recipe.steps):
        msg = f"Repeated operation in recipe sidecar {source}"
        raise SidecarError(msg)
    return _with_all_builtin_ops(steps_by_op)


def _with_all_builtin_ops(steps_by_op: dict[str, Step]) -> Recipe:
    """Return the steps in app order, adding absent ops at their defaults."""
    steps = [steps_by_op.get(name, Step(op=name)) for name in BUILTIN_OP_NAMES]
    return validate_recipe(Recipe(steps=steps))
