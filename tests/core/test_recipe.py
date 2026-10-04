"""Tests for core.recipe models and JSON round-trip."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from photoai.core.recipe import Param, Recipe, Step


def test_param_construction() -> None:
    p = Param(name="ev", min=-3, max=3, default=0, step=0.1, label="Exposure")
    assert p.name == "ev"
    assert p.min == -3
    assert p.max == 3
    assert p.default == 0
    assert p.step == 0.1
    assert p.label == "Exposure"


def test_param_default_step() -> None:
    p = Param(name="amount", min=0, max=100, default=50, label="Amount")
    assert p.step == 1.0


def test_param_rejects_min_greater_than_max() -> None:
    with pytest.raises(ValidationError):
        Param(name="x", min=5, max=1, default=3, label="X")


def test_param_rejects_default_outside_range() -> None:
    with pytest.raises(ValidationError):
        Param(name="x", min=0, max=1, default=2, label="X")


def test_param_rejects_non_positive_step() -> None:
    with pytest.raises(ValidationError):
        Param(name="x", min=0, max=1, default=0.5, step=0, label="X")
    with pytest.raises(ValidationError):
        Param(name="x", min=0, max=1, default=0.5, step=-0.1, label="X")


def test_step_defaults() -> None:
    step = Step(op="exposure")
    assert step.enabled is True
    assert step.params == {}
    assert step.source == "user"
    assert step.reason is None


def test_step_rejects_invalid_source() -> None:
    with pytest.raises(ValidationError):
        Step(op="exposure", source="robot")  # type: ignore[arg-type]


def test_recipe_empty_default() -> None:
    recipe = Recipe()
    assert recipe.steps == []


def test_json_round_trip() -> None:
    recipe = Recipe(
        steps=[
            Step(
                op="exposure",
                enabled=True,
                params={"ev": 0.5},
                source="ai",
                reason="Underexposed",
            ),
            Step(op="contrast", enabled=False, params={"amount": -20}, source="user"),
        ]
    )
    restored = Recipe.from_json(recipe.to_json())
    assert restored == recipe
    assert restored.steps[0].reason == "Underexposed"
    assert restored.steps[1].enabled is False
    assert restored.steps[1].params["amount"] == -20
