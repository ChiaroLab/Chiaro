"""Scale a suggested step between its op's defaults and the suggested values."""

import math
from typing import Final

from photoai.core.recipe import Param, Recipe, Step
from photoai.core.registry import get, validate_recipe

MAX_STRENGTH: Final = 1.5
_SAME_VALUE_TOLERANCE: Final = 1e-6


def scaled_step(suggested: Step, strength: float) -> Step:
    """Move each param from its default (strength 0) to its suggested value (1) or beyond.

    Params stop at the op's limits.
    """
    params = {
        param.name: param.default + strength * _suggested_change(param, suggested)
        for param in get(suggested.op).params
    }
    scaled = suggested.model_copy(update={"params": params})
    return validate_recipe(Recipe(steps=[scaled])).steps[0]


def strength_of(current: Step, suggested: Step) -> float:
    """Return the strength that gives ``current``, judged by the first param the fix changes."""
    leading = _leading_param(suggested)
    if leading is None:
        return 1.0
    change = current.params.get(leading.name, leading.default) - leading.default
    return change / _suggested_change(leading, suggested)


def rescaled_step(current: Step, suggested: Step, strength: float) -> Step:
    """Change the strength of ``current``, keeping the params the user tuned separately."""
    rescaled = scaled_step(suggested, strength)
    kept = {name: current.params[name] for name in _tuned_params(current, suggested)}
    return rescaled.model_copy(update={"params": {**rescaled.params, **kept}})


def _tuned_params(current: Step, suggested: Step) -> list[str]:
    """Return the params that don't match the strength shown by the leading param."""
    leading = _leading_param(suggested)
    weakest = strongest = strength_of(current, suggested)
    if leading is not None and current.params[leading.name] in (leading.min, leading.max):
        # Raising the strength no longer moves this param, so the real strength may be higher.
        strongest = max(weakest, MAX_STRENGTH)
    at_weakest = scaled_step(suggested, weakest).params
    at_strongest = scaled_step(suggested, strongest).params
    return [
        name
        for name, value in current.params.items()
        if (leading is None or name != leading.name)
        and not _is_between(value, at_weakest[name], at_strongest[name])
    ]


def _is_between(value: float, one_end: float, other_end: float) -> bool:
    low, high = sorted((one_end, other_end))
    return low - _SAME_VALUE_TOLERANCE <= value <= high + _SAME_VALUE_TOLERANCE


def _leading_param(suggested: Step) -> Param | None:
    """Return the first param the fix changes, if any."""
    for param in get(suggested.op).params:
        if not math.isclose(_suggested_change(param, suggested), 0.0, abs_tol=1e-9):
            return param
    return None


def _suggested_change(param: Param, suggested: Step) -> float:
    return suggested.params.get(param.name, param.default) - param.default
