"""Tests for core.registry registration and recipe validation."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
import pytest

from photoai.core.recipe import Param, Recipe, Step
from photoai.core.registry import (
    clear_registry,
    get,
    names,
    register_op,
    validate_recipe,
)
from photoai.exceptions import DuplicateOpError, UnknownOpError, UnknownParamError

_EV = Param(name="ev", min=-3, max=3, default=0, step=0.1, label="Exposure")


@pytest.fixture(autouse=True)
def _isolate_registry() -> None:
    clear_registry()
    yield
    clear_registry()


def _register_exposure() -> None:
    @register_op("exposure", params=[_EV])
    def exposure(
        img: npt.NDArray[np.float32],
        *,
        ev: float = 0.0,
    ) -> npt.NDArray[np.float32]:
        return img


def test_register_and_get() -> None:
    @register_op("exposure", params=[_EV])
    def exposure(
        img: npt.NDArray[np.float32],
        *,
        ev: float = 0.0,
    ) -> npt.NDArray[np.float32]:
        return img

    entry = get("exposure")
    assert entry.name == "exposure"
    assert entry.func is exposure
    assert entry.params == (_EV,)
    assert names() == ["exposure"]


def test_duplicate_register_raises() -> None:
    _register_exposure()

    with pytest.raises(DuplicateOpError, match="already registered"):

        @register_op("exposure", params=[_EV])
        def exposure_dup(
            img: npt.NDArray[np.float32],
            *,
            ev: float = 0.0,
        ) -> npt.NDArray[np.float32]:
            return img


def test_get_unknown_raises() -> None:
    with pytest.raises(UnknownOpError, match="Unknown op"):
        get("missing")


def test_validate_clamps_high_and_low() -> None:
    _register_exposure()
    recipe = Recipe(
        steps=[
            Step(op="exposure", params={"ev": 10}),
            Step(op="exposure", params={"ev": -10}),
        ]
    )
    result = validate_recipe(recipe)
    assert result.steps[0].params["ev"] == 3.0
    assert result.steps[1].params["ev"] == -3.0


def test_validate_rejects_unknown_op() -> None:
    recipe = Recipe(steps=[Step(op="nope", params={})])
    with pytest.raises(UnknownOpError, match="Unknown op"):
        validate_recipe(recipe)


def test_validate_rejects_unknown_param_key() -> None:
    _register_exposure()
    recipe = Recipe(steps=[Step(op="exposure", params={"ev": 1, "bogus": 2})])
    with pytest.raises(UnknownParamError, match="Unknown param"):
        validate_recipe(recipe)


def test_validate_fills_missing_params_with_defaults() -> None:
    _register_exposure()
    recipe = Recipe(steps=[Step(op="exposure", params={})])
    result = validate_recipe(recipe)
    assert result.steps[0].params == {"ev": 0.0}


def test_validate_preserves_metadata_and_disabled() -> None:
    _register_exposure()
    recipe = Recipe(
        steps=[
            Step(
                op="exposure",
                enabled=False,
                params={"ev": 1.5},
                source="ai",
                reason="Lift shadows",
            )
        ]
    )
    result = validate_recipe(recipe)
    step = result.steps[0]
    assert step.enabled is False
    assert step.source == "ai"
    assert step.reason == "Lift shadows"
    assert step.params["ev"] == 1.5
