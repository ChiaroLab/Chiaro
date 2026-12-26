"""Operation registry: name -> function + param schema."""

from collections.abc import Callable, Sequence
from typing import TypeVar

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict

from photoai.core.recipe import Param, Recipe, Step
from photoai.exceptions import DuplicateOpError, UnknownOpError, UnknownParamError
from photoai.log import get_logger

OpFn = Callable[..., npt.NDArray[np.float32]]
F = TypeVar("F", bound=OpFn)

logger = get_logger(__name__)


class RegisteredOp(BaseModel):
    """A registered image op and its parameter schema."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    name: str
    func: OpFn
    params: tuple[Param, ...]
    per_pixel: bool = False


_REGISTRY: dict[str, RegisteredOp] = {}


def register_op(
    name: str,
    *,
    params: Sequence[Param],
    per_pixel: bool = False,
) -> Callable[[F], F]:
    """Decorator: register a pure ``op(img, **params) -> img``.

    ``per_pixel`` ops compute each pixel from that pixel alone, so they can run on parts
    of a photo.
    """

    def decorator(func: F) -> F:
        if name in _REGISTRY:
            msg = f"Op '{name}' is already registered"
            raise DuplicateOpError(msg)
        _REGISTRY[name] = RegisteredOp(
            name=name, func=func, params=tuple(params), per_pixel=per_pixel
        )
        logger.debug("Registered op '%s' (%d params)", name, len(params))
        return func

    return decorator


def get(name: str) -> RegisteredOp:
    """Return the registered op, or raise UnknownOpError if unknown."""
    try:
        return _REGISTRY[name]
    except KeyError as exc:
        msg = f"Unknown op '{name}'"
        raise UnknownOpError(msg) from exc


def names() -> list[str]:
    """Sorted list of registered op names."""
    return sorted(_REGISTRY)


def clear_registry() -> None:
    """Remove all registered ops (for tests)."""
    _REGISTRY.clear()


def validate_recipe(recipe: Recipe) -> Recipe:
    """Return a new Recipe with params clamped/filled; reject unknown ops/keys."""
    validated: list[Step] = []
    for step in recipe.steps:
        try:
            registered = _REGISTRY[step.op]
        except KeyError as exc:
            msg = f"Unknown op '{step.op}'"
            raise UnknownOpError(msg) from exc

        schema = {p.name: p for p in registered.params}
        unknown = set(step.params) - set(schema)
        if unknown:
            keys = ", ".join(sorted(unknown))
            msg = f"Unknown param(s) for op '{step.op}': {keys}"
            raise UnknownParamError(msg)

        clamped: dict[str, float] = {}
        for param in registered.params:
            value = step.params.get(param.name, param.default)
            clamped[param.name] = min(param.max, max(param.min, float(value)))

        validated.append(
            Step(
                op=step.op,
                enabled=step.enabled,
                params=clamped,
                source=step.source,
                reason=step.reason,
            )
        )
    logger.debug("Validated recipe (%d steps)", len(validated))
    return Recipe(steps=validated)
