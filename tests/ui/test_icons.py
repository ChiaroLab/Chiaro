"""Design icons render to pixmaps."""

import pytest
from PySide6.QtGui import QColor
from pytestqt.qtbot import QtBot

from photoai.ui.icons import ICON_NAMES, icon, icon_pixmap


@pytest.mark.parametrize("name", ICON_NAMES)
def test_every_icon_draws_something(qtbot: QtBot, name: str) -> None:
    pixmap = icon_pixmap(name, QColor("white"), size=24)

    assert not pixmap.isNull()
    assert pixmap.deviceIndependentSize().width() == 24
    image = pixmap.toImage()
    painted = any(
        image.pixelColor(x, y).alpha() > 0
        for x in range(image.width())
        for y in range(image.height())
    )
    assert painted, f"icon '{name}' rendered fully transparent"


def test_icon_uses_requested_colour(qtbot: QtBot) -> None:
    image = icon_pixmap("minus", QColor(255, 0, 0), size=24, stroke=4).toImage()

    centre = image.pixelColor(image.width() // 2, image.height() // 2)
    assert (centre.red(), centre.green(), centre.blue()) == (255, 0, 0)


def test_unknown_icon_raises(qtbot: QtBot) -> None:
    with pytest.raises(KeyError):
        icon_pixmap("no-such-icon", QColor("white"))


def test_icon_wraps_pixmap(qtbot: QtBot) -> None:
    assert not icon("check", QColor("white")).isNull()
