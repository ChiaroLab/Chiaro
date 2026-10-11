"""EditorSession preview scheduling (job lifetime)."""

from pathlib import Path

from PySide6.QtGui import QPixmap
from pytestqt.qtbot import QtBot

from photoai.core.image_io import load
from photoai.ui.editor_session import EditorSession

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "images" / "01_good.jpg"


def test_set_source_emits_preview_ready(qtbot: QtBot) -> None:
    session = EditorSession()
    data = load(_FIXTURE)

    with qtbot.waitSignal(session.preview_ready, timeout=10_000) as blocker:
        session.set_source(data)

    before, after = blocker.args
    assert isinstance(before, QPixmap)
    assert isinstance(after, QPixmap)
    assert not before.isNull()
    assert not after.isNull()
    assert before.size() == after.size()
