"""Scaling a suggested step between the op's defaults and beyond the suggestion."""

import pytest

from photoai.core.ops import ensure_ops_registered
from photoai.core.recipe import Step
from photoai.core.strength import scaled_step, strength_of


@pytest.fixture(autouse=True)
def _ops_registered() -> None:
    ensure_ops_registered()


_SHARPEN = Step(op="sharpen", params={"amount": 100.0, "radius": 2.0}, source="ai", reason="Soft")


def test_strength_moves_every_param_from_its_default() -> None:
    assert scaled_step(_SHARPEN, 0.0).params == {"amount": 0.0, "radius": 1.0}
    assert scaled_step(_SHARPEN, 0.5).params == {"amount": 50.0, "radius": 1.5}
    assert scaled_step(_SHARPEN, 1.0) == _SHARPEN


def test_strength_stops_at_the_limits_of_the_op() -> None:
    full = Step(op="contrast", params={"amount": 90.0}, source="ai")

    assert scaled_step(full, 1.5).params == {"amount": 100.0}


@pytest.mark.parametrize("strength", [0.0, 0.4, 1.0, 1.5])
def test_strength_is_read_back_from_a_scaled_step(strength: float) -> None:
    assert strength_of(scaled_step(_SHARPEN, strength), _SHARPEN) == pytest.approx(strength)


def test_params_the_suggestion_leaves_alone_do_not_count() -> None:
    suggested = Step(op="white_balance", params={"temperature": 0.0, "tint": 40.0})
    current = Step(op="white_balance", params={"temperature": 30.0, "tint": 20.0})

    assert strength_of(current, suggested) == pytest.approx(0.5)
