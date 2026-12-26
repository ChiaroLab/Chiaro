"""Scale a suggested step between its op's defaults and the suggested values."""

import math

from photoai.core.recipe import Recipe, Step
from photoai.core.registry import get, validate_recipe


def scaled_step(suggested: Step, strength: float) -> Step:
    """Move each param from its default (strength 0) to its suggested value (1) or beyond.

    Params stop at the op's limits.
    """
    params = {
        param.name: param.default
        + strength * (suggested.params.get(param.name, param.default) - param.default)
        for param in get(suggested.op).params
    }
    scaled = suggested.model_copy(update={"params": params})
    return validate_recipe(Recipe(steps=[scaled])).steps[0]


def strength_of(current: Step, suggested: Step) -> float:
    """Return the strength that gives ``current``, judged by the first param the fix changes."""
    for param in get(suggested.op).params:
        change = suggested.params.get(param.name, param.default) - param.default
        if not math.isclose(change, 0.0, abs_tol=1e-9):
            return (current.params.get(param.name, param.default) - param.default) / change
    return 1.0
