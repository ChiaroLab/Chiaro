"""Tests for core.pipeline Renderer: ordering, preview, and step caching."""

import tracemalloc
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np
import numpy.typing as npt
import pytest

import photoai.core.ops  # noqa: F401 — ensure builtins importable
from photoai.core.image_io import load
from photoai.core.ops import ensure_ops_registered
from photoai.core.pipeline import PREVIEW_LONG_EDGE, Renderer, downscale_for_preview
from photoai.core.recipe import Param, Recipe, Step
from photoai.core.registry import clear_registry, get, register_op, validate_recipe

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "images"
SAMPLE = FIXTURES / "01_good_1.jpg"


@pytest.fixture
def sample_img() -> npt.NDArray[np.float32]:
    return load(SAMPLE).pixels


@pytest.fixture(autouse=True)
def _ops_registered() -> None:
    ensure_ops_registered()
    yield


def _manual_apply(
    img: npt.NDArray[np.float32],
    recipe: Recipe,
) -> npt.NDArray[np.float32]:
    recipe = validate_recipe(recipe)
    out = img
    for step in recipe.steps:
        if not step.enabled:
            continue
        out = get(step.op).func(out, **step.params)
    return np.clip(out, 0.0, 1.0)


def test_render_applies_enabled_steps_in_order(sample_img: npt.NDArray[np.float32]) -> None:
    recipe = Recipe(
        steps=[
            Step(op="exposure", params={"ev": 0.5}),
            Step(op="contrast", params={"amount": 30}),
        ]
    )
    renderer = Renderer()
    # Image already small — preview == full path shape-wise for fixtures
    out = renderer.render(sample_img, recipe, preview=True)
    expected = _manual_apply(downscale_for_preview(sample_img), recipe)
    assert out.shape == expected.shape
    assert np.allclose(out, expected, atol=1e-5)


def test_disabled_steps_are_skipped(sample_img: npt.NDArray[np.float32]) -> None:
    recipe = Recipe(
        steps=[
            Step(op="exposure", params={"ev": 1.0}),
            Step(op="contrast", enabled=False, params={"amount": 80}),
            Step(op="saturation", params={"amount": 40}),
        ]
    )
    out = Renderer().render(sample_img, recipe, preview=True)
    expected = _manual_apply(downscale_for_preview(sample_img), recipe)
    assert np.allclose(out, expected, atol=1e-5)


def test_downscaling_to_an_explicit_size_ignores_the_configured_one() -> None:
    img = np.zeros((300, 600, 3), dtype=np.float32)

    assert downscale_for_preview(img, long_edge=200).shape == (100, 200, 3)


def test_preview_downscales_long_edge() -> None:
    img = np.zeros((2000, 3000, 3), dtype=np.float32)
    img[:, :, 0] = 0.25
    out = Renderer().render(img, Recipe(), preview=True)
    assert max(out.shape[0], out.shape[1]) == PREVIEW_LONG_EDGE
    assert out.shape[2] == 3
    assert out.dtype == np.float32


def test_preview_does_not_upscale_small_image() -> None:
    img = np.full((100, 200, 3), 0.5, dtype=np.float32)
    out = Renderer().render(img, Recipe(), preview=True)
    assert out.shape == img.shape


def test_full_res_keeps_input_shape() -> None:
    img = np.zeros((2000, 3000, 3), dtype=np.float32)
    recipe = Recipe(steps=[Step(op="exposure", params={"ev": 0.25})])
    out = Renderer().render(img, recipe, preview=False)
    assert out.shape == img.shape


def test_preview_matches_manual_downscale_then_ops(
    sample_img: npt.NDArray[np.float32],
) -> None:
    recipe = Recipe(
        steps=[
            Step(op="exposure", params={"ev": -0.3}),
            Step(op="vibrance", params={"amount": 25}),
        ]
    )
    base = downscale_for_preview(sample_img)
    expected = _manual_apply(base, recipe)
    out = Renderer().render(sample_img, recipe, preview=True)
    assert np.allclose(out, expected, atol=1e-5)


def test_returned_array_mutation_does_not_corrupt_cache(
    sample_img: npt.NDArray[np.float32],
) -> None:
    recipe = Recipe(steps=[Step(op="exposure", params={"ev": 0.5})])
    renderer = Renderer()
    first = renderer.render(sample_img, recipe, preview=True)
    snapshot = first.copy()
    first[:] = 0.0
    second = renderer.render(sample_img, recipe, preview=True)
    assert np.allclose(second, snapshot, atol=1e-5)


def test_prefix_cache_reruns_from_changed_step_only() -> None:
    clear_registry()
    counts = {"a": 0, "b": 0, "c": 0}
    amount = Param(name="amount", min=0, max=100, default=0, step=1, label="Amount")

    @register_op("count_a", params=[amount])
    def count_a(
        img: npt.NDArray[np.float32],
        *,
        amount: float = 0.0,
    ) -> npt.NDArray[np.float32]:
        counts["a"] += 1
        return (img + amount * 0.001).astype(np.float32, copy=False)

    @register_op("count_b", params=[amount])
    def count_b(
        img: npt.NDArray[np.float32],
        *,
        amount: float = 0.0,
    ) -> npt.NDArray[np.float32]:
        counts["b"] += 1
        return (img + amount * 0.001).astype(np.float32, copy=False)

    @register_op("count_c", params=[amount])
    def count_c(
        img: npt.NDArray[np.float32],
        *,
        amount: float = 0.0,
    ) -> npt.NDArray[np.float32]:
        counts["c"] += 1
        return (img + amount * 0.001).astype(np.float32, copy=False)

    img = np.full((64, 64, 3), 0.2, dtype=np.float32)
    renderer = Renderer()
    recipe1 = Recipe(
        steps=[
            Step(op="count_a", params={"amount": 1}),
            Step(op="count_b", params={"amount": 2}),
            Step(op="count_c", params={"amount": 3}),
        ]
    )
    renderer.render(img, recipe1, preview=True)
    assert counts == {"a": 1, "b": 1, "c": 1}

    recipe2 = Recipe(
        steps=[
            Step(op="count_a", params={"amount": 1}),
            Step(op="count_b", params={"amount": 2}),
            Step(op="count_c", params={"amount": 9}),
        ]
    )
    renderer.render(img, recipe2, preview=True)
    assert counts == {"a": 1, "b": 1, "c": 2}

    recipe3 = Recipe(
        steps=[
            Step(op="count_a", params={"amount": 5}),
            Step(op="count_b", params={"amount": 2}),
            Step(op="count_c", params={"amount": 9}),
        ]
    )
    renderer.render(img, recipe3, preview=True)
    assert counts == {"a": 2, "b": 2, "c": 3}

    clear_registry()
    ensure_ops_registered()


def test_new_image_identity_clears_preview_cache() -> None:
    clear_registry()
    calls = {"n": 0}
    amount = Param(name="amount", min=0, max=100, default=0, step=1, label="Amount")

    @register_op("count_once", params=[amount])
    def count_once(
        img: npt.NDArray[np.float32],
        *,
        amount: float = 0.0,
    ) -> npt.NDArray[np.float32]:
        calls["n"] += 1
        return img.copy()

    img_a = np.full((32, 32, 3), 0.1, dtype=np.float32)
    img_b = np.full((32, 32, 3), 0.9, dtype=np.float32)
    recipe = Recipe(steps=[Step(op="count_once", params={"amount": 1})])
    renderer = Renderer()
    renderer.render(img_a, recipe, preview=True)
    renderer.render(img_a, recipe, preview=True)
    assert calls["n"] == 1
    renderer.render(img_b, recipe, preview=True)
    assert calls["n"] == 2

    clear_registry()
    ensure_ops_registered()


def test_toggling_enabled_invalidates_from_that_step() -> None:
    clear_registry()
    counts = {"a": 0, "b": 0}
    amount = Param(name="amount", min=0, max=100, default=0, step=1, label="Amount")

    @register_op("count_a", params=[amount])
    def count_a(
        img: npt.NDArray[np.float32],
        *,
        amount: float = 0.0,
    ) -> npt.NDArray[np.float32]:
        counts["a"] += 1
        return img.copy()

    @register_op("count_b", params=[amount])
    def count_b(
        img: npt.NDArray[np.float32],
        *,
        amount: float = 0.0,
    ) -> npt.NDArray[np.float32]:
        counts["b"] += 1
        return img.copy()

    img = np.full((32, 32, 3), 0.3, dtype=np.float32)
    renderer = Renderer()
    on = Recipe(
        steps=[
            Step(op="count_a", params={"amount": 1}),
            Step(op="count_b", params={"amount": 1}),
        ]
    )
    renderer.render(img, on, preview=True)
    assert counts == {"a": 1, "b": 1}

    off = Recipe(
        steps=[
            Step(op="count_a", params={"amount": 1}),
            Step(op="count_b", enabled=False, params={"amount": 1}),
        ]
    )
    renderer.render(img, off, preview=True)
    # step b fingerprint changed (enabled); a unchanged
    assert counts == {"a": 1, "b": 1}

    clear_registry()
    ensure_ops_registered()


@pytest.fixture(scope="module")
def textured_img() -> npt.NDArray[np.float32]:
    """Photo-like fine detail at twice the preview's size."""
    noise = np.random.default_rng(1).random((2400, 3200, 3), dtype=np.float32)
    texture = cv2.GaussianBlur(noise, (0, 0), 2.0)
    return cv2.normalize(texture, None, 0.0, 1.0, cv2.NORM_MINMAX)


@pytest.mark.parametrize("radius", [0.5, 1.0, 3.0, 10.0])
def test_sharpened_preview_matches_the_full_render(
    textured_img: npt.NDArray[np.float32], radius: float
) -> None:
    recipe = Recipe(steps=[Step(op="sharpen", params={"amount": 150, "radius": radius})])

    preview = Renderer().render(textured_img, recipe, preview=True)
    full = Renderer().render(textured_img, recipe, preview=False)

    mean_error = float(np.mean(np.abs(preview - downscale_for_preview(full))))
    assert mean_error < 1 / 255


def _gray_pixels(*values: float) -> npt.NDArray[np.float32]:
    return np.repeat(np.array(values, dtype=np.float32)[np.newaxis, :, np.newaxis], 3, axis=2)


@pytest.mark.parametrize("preview", [True, False])
def test_lowering_highlights_recovers_detail_lost_to_brightening(preview: bool) -> None:
    img = _gray_pixels(0.6, 0.8, 0.95)
    recipe = Recipe(
        steps=[
            Step(op="exposure", params={"ev": 1.0}),
            Step(op="highlights", params={"amount": -100}),
        ]
    )

    tones = Renderer().render(img, recipe, preview=preview)[0, :, 0]

    assert np.all(np.diff(tones) > 1 / 255)
    assert float(tones.max()) < 1.0


@pytest.mark.parametrize(
    ("op", "param"),
    [
        ("contrast", "amount"),
        ("shadows", "amount"),
        ("white_balance", "temperature"),
        ("saturation", "amount"),
        ("vibrance", "amount"),
    ],
)
@pytest.mark.parametrize("value", [-20, 20])
def test_tonal_ops_keep_detail_above_white(op: str, param: str, value: float) -> None:
    out = get(op).func(_gray_pixels(1.2, 1.6, 1.9), **{param: value})

    assert np.all(np.diff(out[0].mean(axis=1)) > 1 / 255)
    assert float(out.max()) > 1.0


@pytest.mark.parametrize("preview", [True, False])
def test_rendered_pixels_stay_in_range(sample_img: npt.NDArray[np.float32], preview: bool) -> None:
    recipe = Recipe(
        steps=[
            Step(op="exposure", params={"ev": 1.0}),
            Step(op="saturation", params={"amount": 100}),
        ]
    )

    out = Renderer().render(sample_img, recipe, preview=preview)

    assert out.dtype == np.float32
    assert float(out.min()) >= 0.0
    assert float(out.max()) <= 1.0


def test_sharpening_halos_do_not_grow_with_values_above_white() -> None:
    edge = np.full((9, 18, 3), 0.3, dtype=np.float32)
    edge[:, 9:] = 3.0
    sharpen = get("sharpen").func

    out = sharpen(edge, amount=100, radius=1.0)

    np.testing.assert_array_equal(out, sharpen(np.minimum(edge, 1.0), amount=100, radius=1.0))


_ACTIVE_STEPS = [
    Step(op="exposure", params={"ev": 0.5}),
    Step(op="contrast", params={"amount": 20}),
    Step(op="highlights", params={"amount": -40}),
    Step(op="shadows", params={"amount": 30}),
    Step(op="white_balance", params={"temperature": 20, "tint": 5}),
    Step(op="saturation", params={"amount": 15}),
    Step(op="vibrance", params={"amount": 20}),
    Step(op="sharpen", params={"amount": 60, "radius": 1.0}),
    Step(op="rotate", params={"angle": 2.0}),
    Step(op="crop", params={"left": 0.1, "right": 0.9}),
]


@pytest.fixture
def temporary_registry() -> Iterator[None]:
    clear_registry()
    yield
    clear_registry()
    ensure_ops_registered()


@pytest.mark.parametrize("preview", [True, False])
def test_steps_at_their_defaults_are_not_run(temporary_registry: None, preview: bool) -> None:
    calls: list[float] = []
    amount = Param(name="amount", min=0, max=100, default=0, label="Amount")

    @register_op("count", params=[amount])
    def count(img: npt.NDArray[np.float32], *, amount: float) -> npt.NDArray[np.float32]:
        calls.append(amount)
        return img.copy()

    img = np.full((8, 8, 3), 0.5, dtype=np.float32)
    recipe = Recipe(steps=[Step(op="count"), Step(op="count", params={"amount": 1})])

    Renderer().render(img, recipe, preview=preview)

    assert calls == [1]


def test_full_render_matches_applying_each_step_to_the_whole_photo(
    textured_img: npt.NDArray[np.float32],
) -> None:
    recipe = Recipe(steps=_ACTIVE_STEPS)
    img = textured_img[:603, :805]  # several strips, the last one shorter

    out = Renderer().render(img, recipe, preview=False)

    np.testing.assert_allclose(out, _manual_apply(img, recipe), atol=1e-6)


def test_full_render_needs_little_memory_beyond_its_result(
    textured_img: npt.NDArray[np.float32],
) -> None:
    tracemalloc.start()
    Renderer().render(textured_img, Recipe(steps=_ACTIVE_STEPS[:7]), preview=False)
    peak_bytes = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    assert peak_bytes < 1.5 * textured_img.nbytes


def test_full_render_reports_a_failing_step(temporary_registry: None) -> None:
    amount = Param(name="amount", min=0, max=100, default=0, label="Amount")

    @register_op("broken", params=[amount], per_pixel=True)
    def broken(img: npt.NDArray[np.float32], *, amount: float) -> npt.NDArray[np.float32]:
        msg = "broken step"
        raise RuntimeError(msg)

    img = np.zeros((8, 8, 3), dtype=np.float32)
    recipe = Recipe(steps=[Step(op="broken", params={"amount": 1})])

    with pytest.raises(RuntimeError, match="broken step"):
        Renderer().render(img, recipe, preview=False)
