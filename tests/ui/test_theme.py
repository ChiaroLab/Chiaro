"""Theme tokens, style sheet substitution, and bundled font loading."""

import pytest
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QPalette
from PySide6.QtWidgets import QApplication, QLabel
from pytestqt.qtbot import QtBot

from photoai.ui import theme


def test_qcolor_returns_token_colour(qtbot: QtBot) -> None:
    assert theme.qcolor("accent") == QColor(0xF0, 0xA6, 0x46)
    assert theme.qcolor("line").alpha() == 18


def test_qcolor_unknown_token_raises(qtbot: QtBot) -> None:
    with pytest.raises(KeyError):
        theme.qcolor("no-such-token")


def test_stylesheet_has_no_unresolved_placeholders(qtbot: QtBot) -> None:
    sheet = theme.build_stylesheet()

    assert "$" not in sheet
    assert theme.qcolor("accent").name(QColor.NameFormat.HexArgb) in sheet
    assert theme.FONT_FAMILY in sheet


def test_load_fonts_registers_figtree(qtbot: QtBot) -> None:
    assert theme.load_fonts()
    assert theme.FONT_FAMILY in QFontDatabase.families()
    # A second call must not fail or register the family twice.
    assert theme.load_fonts()


def test_bundled_font_has_distinct_weights(qtbot: QtBot) -> None:
    theme.load_fonts()

    def advance(weight: QFont.Weight) -> int:
        font = QFont(theme.FONT_FAMILY)
        font.setPixelSize(40)
        font.setWeight(weight)
        return QFontMetrics(font).horizontalAdvance("Hamburgefonstiv")

    # Heavier weights are wider; equal advances mean the weight was ignored.
    widths = [advance(w) for w in (QFont.Weight.Normal, QFont.Weight.DemiBold, QFont.Weight.Bold)]
    assert widths == sorted(set(widths))


def test_apply_theme_sets_font_and_stylesheet(qtbot: QtBot) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    previous_font = app.font()
    previous_palette = app.palette()
    try:
        theme.apply_theme(app)

        assert app.font().family() == theme.FONT_FAMILY
        assert app.font().pixelSize() == theme.BASE_FONT_PX
        assert app.styleSheet() == theme.build_stylesheet()
        assert app.palette().color(QPalette.ColorRole.Window) == theme.qcolor("panel")
        assert app.palette().color(QPalette.ColorRole.Text) == theme.qcolor("text")
    finally:
        app.setStyleSheet("")
        app.setFont(previous_font)
        app.setPalette(previous_palette)


def test_palette_dims_disabled_text(qtbot: QtBot) -> None:
    palette = theme.build_palette()

    disabled = palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)
    assert disabled == theme.qcolor("text3")
    assert palette.color(QPalette.ColorRole.Highlight) == theme.qcolor("accent")


def test_app_icon_renders_logo(qtbot: QtBot) -> None:
    icon = theme.app_icon()

    assert not icon.isNull()
    image = icon.pixmap(64, 64).toImage()
    assert not image.isNull()
    # Left half is the dull "before" photo, right half the bright "after".
    assert image.pixelColor(48, 20).lightness() > image.pixelColor(16, 20).lightness()


def test_set_style_property_updates_property(qtbot: QtBot) -> None:
    label = QLabel("x")
    qtbot.addWidget(label)

    theme.set_style_property(label, "selected", True)

    assert label.property("selected") is True
