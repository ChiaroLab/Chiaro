"""EditorSession preview scheduling (job lifetime)."""

from pathlib import Path

import numpy as np
from pytestqt.qtbot import QtBot

from photoai.core.image_io import load
from photoai.ui.editor_session import EditorSession

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "images" / "01_good.jpg"


def test_set_source_emits_preview_ready(qtbot: QtBot) -> None:
    session = EditorSession()
    data = load(_FIXTURE)

    with qtbot.waitSignal(session.preview_ready, timeout=10_000) as blocker:
        session.set_source(data)

    pixels = blocker.args[0]
    assert isinstance(pixels, np.ndarray)
    assert pixels.ndim == 3
    assert pixels.shape[2] == 3
