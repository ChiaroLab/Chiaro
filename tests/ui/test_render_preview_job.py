"""pytest-qt tests for RenderPreviewJob."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QPixmap
from pytestqt.qtbot import QtBot

from photoai.core.image_io import ImageData
from photoai.core.pipeline import Renderer
from photoai.core.recipe import Recipe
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
