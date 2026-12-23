"""pytest-qt tests for RenderPreviewJob."""

from collections.abc import Iterator

import numpy as np
import numpy.typing as npt
import pytest
from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QPixmap
from pytestqt.qtbot import QtBot

from photoai.core.image_io import ImageData
from photoai.core.ops import ensure_ops_registered
from photoai.core.pipeline import Renderer
from photoai.core.recipe import Param, Recipe, Step
from photoai.core.registry import clear_registry, register_op
from photoai.ui.workers import RenderPreviewJob


def test_empty_recipe_emits_same_size_pixmaps(qtbot: QtBot) -> None:
    pixels = np.zeros((32, 48, 3), dtype=np.float32)
    pixels[:, :, 0] = 0.25
    image = ImageData(pixels=pixels)
    renderer = Renderer()
    job = RenderPreviewJob(
        image,
        Recipe(),
        renderer,
        generation=7,
        clear_first=True,
    )

    with qtbot.waitSignal(job.signals.finished, timeout=5000) as blocker:
        QThreadPool.globalInstance().start(job)

    generation, before, after = blocker.args
    assert generation == 7
    assert isinstance(before, QPixmap)
    assert isinstance(after, QPixmap)
    assert not before.isNull()
    assert not after.isNull()
    assert before.size() == after.size()


@pytest.fixture
def op_calls() -> Iterator[list[str]]:
    """Names of the ops run, in order; registers the counting ops "first" and "second"."""
    calls: list[str] = []
    amount = Param(name="amount", min=0, max=100, default=0, label="Amount")

    def register_counting(op_name: str) -> None:
        @register_op(op_name, params=[amount])
        def count(img: npt.NDArray[np.float32], *, amount: float) -> npt.NDArray[np.float32]:
            calls.append(op_name)
            return img.copy()

    clear_registry()
    register_counting("first")
    register_counting("second")
    yield calls
    clear_registry()
    ensure_ops_registered()


def test_next_preview_reruns_only_from_the_changed_step(qtbot: QtBot, op_calls: list[str]) -> None:
    image = ImageData(pixels=np.full((32, 48, 3), 0.5, dtype=np.float32))
    renderer = Renderer()

    def run_job(second_amount: float) -> None:
        recipe = Recipe(
            steps=[Step(op="first"), Step(op="second", params={"amount": second_amount})]
        )
        RenderPreviewJob(image, recipe, renderer, generation=1).run()

    run_job(second_amount=1)
    op_calls.clear()
    run_job(second_amount=2)

    assert op_calls == ["second"]
