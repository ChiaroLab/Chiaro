"""Export dialog: defaults, format-dependent quality, and file-name validation."""

import pytest
from PySide6.QtWidgets import QAbstractButton, QDialog, QLabel, QLineEdit, QPushButton
from pytestqt.qtbot import QtBot

from photoai.core.image_io import MetadataPolicy
from photoai.ui.export_dialog import ExportDialog, ExportOptions, is_valid_file_name
from photoai.ui.widgets.buttons import NOT_AVAILABLE_TOOLTIP
from photoai.ui.widgets.check_toggle import CheckToggle
from photoai.ui.widgets.segmented import SegmentedControl
from photoai.ui.widgets.slider import LabeledSlider


def _dialog(qtbot: QtBot, name: str = "lake-edited") -> ExportDialog:
    dialog = ExportDialog(name, (6000, 4000))
    qtbot.addWidget(dialog)
    return dialog


def _button(dialog: ExportDialog, text: str) -> QPushButton:
    return next(b for b in dialog.findChildren(QPushButton) if b.text() == text)


def _label_texts(dialog: ExportDialog) -> list[str]:
    return [label.text() for label in dialog.findChildren(QLabel)]


def test_defaults_are_jpeg_at_existing_quality(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot)

    assert dialog.windowTitle() == "Export photo"
    assert dialog.options() == ExportOptions(name="lake-edited", suffix=".jpg", quality=95)
    assert ".jpg" in _label_texts(dialog)
    assert "Higher quality means a larger file." in _label_texts(dialog)


def test_lossless_format_disables_quality_and_explains_why(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot)
    quality = dialog.findChild(LabeledSlider)
    assert quality is not None
    assert quality.isEnabled()

    dialog.select_format(".png")

    assert not quality.isEnabled()
    assert dialog.options().suffix == ".png"
    assert ".png" in _label_texts(dialog)
    assert "PNG is lossless, so there's no quality setting." in _label_texts(dialog)

    dialog.select_format(".jpg")
    assert quality.isEnabled()


def test_quality_slider_feeds_options(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot)
    quality = dialog.findChild(LabeledSlider)
    assert quality is not None

    quality.set_value(60)

    assert dialog.options().quality == 60
    assert quality.value_text() == "60%"


def test_unknown_format_raises(qtbot: QtBot) -> None:
    with pytest.raises(KeyError, match="Unknown export format"):
        _dialog(qtbot).select_format(".gif")


@pytest.mark.parametrize(
    ("name", "valid"),
    [
        ("photo", True),
        ("  spaced name  ", True),
        ("", False),
        ("   ", False),
        ("a/b", False),
        ("a\\b", False),
        ("..", False),
        ("what?", False),
    ],
)
def test_file_name_validation(name: str, valid: bool) -> None:
    assert is_valid_file_name(name) is valid


def test_invalid_name_blocks_export(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot)
    edit = dialog.findChild(QLineEdit)
    assert edit is not None
    export = _button(dialog, "Export")
    assert export.isEnabled()

    edit.setText("../escape")
    assert not export.isEnabled()

    edit.setText("  holiday  ")
    assert export.isEnabled()
    assert dialog.options().name == "holiday"


def _toggle(dialog: ExportDialog, name: str) -> CheckToggle:
    return next(t for t in dialog.findChildren(CheckToggle) if t.accessibleName() == name)


def test_location_is_left_out_unless_asked_for(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot)
    assert dialog.options().metadata is MetadataPolicy.NO_LOCATION

    _toggle(dialog, "Keep location").click()

    assert dialog.options().metadata is MetadataPolicy.KEEP_ALL


def test_dropping_metadata_also_drops_the_location(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot)
    location = _toggle(dialog, "Keep location")
    location.click()

    _toggle(dialog, "Keep metadata").click()

    assert dialog.options().metadata is MetadataPolicy.NONE
    assert not location.isEnabled()


def test_size_is_shown_but_unavailable(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot)
    size = dialog.findChild(SegmentedControl)
    assert size is not None

    assert not size.isEnabled()
    assert size.toolTip() == NOT_AVAILABLE_TOOLTIP
    assert size.current() == "Original"
    assert size.button("Original").text() == "Original\n6000×4000"
    assert size.button("Medium").text() == "Medium\n2048×1365"


def test_size_presets_never_upscale(qtbot: QtBot) -> None:
    dialog = ExportDialog("small", (800, 600))
    qtbot.addWidget(dialog)
    size = dialog.findChild(SegmentedControl)
    assert size is not None

    assert size.button("Large").text() == "Large\n800×600"


def test_export_accepts_and_cancel_rejects(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot)
    with qtbot.waitSignal(dialog.accepted):
        _button(dialog, "Export").click()
    assert dialog.result() == QDialog.DialogCode.Accepted

    dialog = _dialog(qtbot)
    with qtbot.waitSignal(dialog.rejected):
        _button(dialog, "Cancel").click()
    assert dialog.result() == QDialog.DialogCode.Rejected


def test_format_cards_are_exclusive(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot)
    cards = [b for b in dialog.findChildren(QAbstractButton) if b.objectName() == "formatCard"]
    assert [card.accessibleName() for card in cards] == ["JPEG", "PNG", "TIFF"]

    cards[2].click()

    assert [card.isChecked() for card in cards] == [False, False, True]
    assert dialog.options().suffix == ".tif"
