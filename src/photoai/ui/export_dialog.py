"""Export dialog: file name, format, quality, and metadata."""

from dataclasses import dataclass
from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from photoai.core.image_io import MetadataPolicy
from photoai.core.recipe import Param
from photoai.ui.theme import set_style_property
from photoai.ui.widgets.buttons import NOT_AVAILABLE_TOOLTIP, make_button
from photoai.ui.widgets.check_toggle import CheckToggle
from photoai.ui.widgets.labels import make_label
from photoai.ui.widgets.segmented import SegmentedControl
from photoai.ui.widgets.slider import LabeledSlider, ValueFormat

_DIALOG_WIDTH: Final = 480
# (label, description, file suffix)
_FORMATS: Final = (
    ("JPEG", "Best for sharing", ".jpg"),
    ("PNG", "Lossless, larger", ".png"),
    ("TIFF", "For print", ".tif"),
)
_LOSSY_SUFFIX: Final = ".jpg"
_QUALITY: Final = Param(name="quality", min=10, max=100, default=95, step=1, label="Quality")
# (label, long edge in pixels); None keeps the original size.
_SIZES: Final[tuple[tuple[str, int | None], ...]] = (
    ("Original", None),
    ("Large", 3840),
    ("Medium", 2048),
    ("Small", 1080),
)
_FORBIDDEN_NAME_CHARS: Final = frozenset('/\\:*?"<>|')
_RESERVED_NAMES: Final = frozenset({".", ".."})


@dataclass(frozen=True)
class ExportOptions:
    """What the user chose in the export dialog."""

    name: str  # file name without extension
    suffix: str  # ".jpg", ".png" or ".tif"
    quality: int  # JPEG quality; ignored by lossless formats
    metadata: MetadataPolicy = MetadataPolicy.NO_LOCATION


def is_valid_file_name(name: str) -> bool:
    """Return True when ``name`` is usable as a file name without a directory part."""
    stripped = name.strip()
    if not stripped or stripped in _RESERVED_NAMES:
        return False
    return not any(char in _FORBIDDEN_NAME_CHARS for char in stripped)


def _scaled_size(size: tuple[int, int], long_edge: int | None) -> tuple[int, int]:
    width, height = size
    if long_edge is None or max(width, height) <= long_edge:
        return size
    scale = long_edge / max(width, height)
    return max(1, round(width * scale)), max(1, round(height * scale))


class _FormatCard(QPushButton):
    """Checkable card with a format name and a one-line description."""

    def __init__(self, title: str, description: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("formatCard")
        self.setCheckable(True)
        self.setFixedHeight(58)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(title)

        self._title = make_label(title, "title")
        self._description = make_label(description, "small")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(3)
        layout.addWidget(self._title)
        layout.addWidget(self._description)
        self.toggled.connect(self._on_toggled)

    def _on_toggled(self, checked: bool) -> None:
        for label in (self._title, self._description):
            set_style_property(label, "selected", checked)


class ExportDialog(QDialog):
    """Collect the export file name, format, quality and metadata choice."""

    def __init__(
        self,
        default_name: str,
        image_size: tuple[int, int],
        parent: QWidget | None = None,
    ) -> None:
        """Build the dialog for a photo of ``image_size`` (width, height) pixels."""
        super().__init__(parent)
        self.setWindowTitle("Export photo")
        self.setFixedWidth(_DIALOG_WIDTH)
        self.setModal(True)

        self._name_edit = QLineEdit(default_name)
        self._name_edit.setAccessibleName("File name")
        self._suffix_label = make_label("", "faint")
        self._format_group = QButtonGroup(self)
        self._suffix_by_card: dict[_FormatCard, str] = {}
        self._quality = LabeledSlider(_QUALITY, ValueFormat(suffix="%"))
        self._quality_note = make_label("", "faint")
        self._export_button = make_button("Export", "primary", height=36)
        self._export_button.setDefault(True)

        body = QVBoxLayout()
        body.setContentsMargins(20, 20, 20, 20)
        body.setSpacing(20)
        body.addLayout(self._build_name_block())
        body.addLayout(self._build_format_block())
        body.addLayout(self._build_quality_block())
        body.addLayout(self._build_size_block(image_size))
        body.addLayout(self._build_metadata_block())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addLayout(body)
        root.addWidget(self._build_footer())

        self._name_edit.textChanged.connect(self._refresh)
        self._format_group.buttonToggled.connect(self._refresh)
        self._refresh()

    def options(self) -> ExportOptions:
        """Return the current choices."""
        return ExportOptions(
            name=self._name_edit.text().strip(),
            suffix=self._selected_suffix(),
            quality=round(self._quality.value()),
            metadata=self._selected_metadata(),
        )

    def select_format(self, suffix: str) -> None:
        """Select the format with file ``suffix``; raise KeyError if unknown."""
        for card, card_suffix in self._suffix_by_card.items():
            if card_suffix == suffix:
                card.setChecked(True)
                return
        msg = f"Unknown export format '{suffix}'"
        raise KeyError(msg)

    def _selected_suffix(self) -> str:
        checked = self._format_group.checkedButton()
        if isinstance(checked, _FormatCard):
            return self._suffix_by_card[checked]
        return _LOSSY_SUFFIX

    def _selected_metadata(self) -> MetadataPolicy:
        if not self._keep_metadata.isChecked():
            return MetadataPolicy.NONE
        if self._keep_location.isChecked():
            return MetadataPolicy.KEEP_ALL
        return MetadataPolicy.NO_LOCATION

    def _refresh(self) -> None:
        suffix = self._selected_suffix()
        lossy = suffix == _LOSSY_SUFFIX
        self._suffix_label.setText(suffix)
        self._quality.setEnabled(lossy)
        if lossy:
            self._quality_note.setText("Higher quality means a larger file.")
        else:
            format_name = next(label for label, _, s in _FORMATS if s == suffix)
            self._quality_note.setText(f"{format_name} is lossless, so there's no quality setting.")
        self._export_button.setEnabled(is_valid_file_name(self._name_edit.text()))

    def _build_name_block(self) -> QVBoxLayout:
        field = QFrame()
        field.setObjectName("fieldFrame")
        field.setFixedHeight(38)
        field_layout = QHBoxLayout(field)
        field_layout.setContentsMargins(12, 0, 12, 0)
        field_layout.setSpacing(4)
        field_layout.addWidget(self._name_edit, 1)
        field_layout.addWidget(self._suffix_label)

        block = QVBoxLayout()
        block.setSpacing(8)
        block.addWidget(make_label("File name", "small"))
        block.addWidget(field)
        return block

    def _build_format_block(self) -> QVBoxLayout:
        cards = QHBoxLayout()
        cards.setSpacing(8)
        for title, description, suffix in _FORMATS:
            card = _FormatCard(title, description)
            self._format_group.addButton(card)
            self._suffix_by_card[card] = suffix
            cards.addWidget(card, 1)
            if suffix == _LOSSY_SUFFIX:
                card.setChecked(True)

        block = QVBoxLayout()
        block.setSpacing(8)
        block.addWidget(make_label("Format", "small"))
        block.addLayout(cards)
        return block

    def _build_quality_block(self) -> QVBoxLayout:
        block = QVBoxLayout()
        block.setSpacing(6)
        block.addWidget(self._quality)
        block.addWidget(self._quality_note)
        return block

    def _build_size_block(self, image_size: tuple[int, int]) -> QVBoxLayout:
        options = []
        for label, long_edge in _SIZES:
            width, height = _scaled_size(image_size, long_edge)
            options.append((label, f"{label}\n{width}×{height}"))
        self._size = SegmentedControl(options, equal_width=True, button_height=44)
        self._size.set_current(_SIZES[0][0])
        # save() has no resize yet, so only the original size can be exported.
        self._size.setEnabled(False)
        self._size.setToolTip(NOT_AVAILABLE_TOOLTIP)

        block = QVBoxLayout()
        block.setSpacing(8)
        block.addWidget(make_label("Size", "small"))
        block.addWidget(self._size)
        return block

    def _build_metadata_block(self) -> QVBoxLayout:
        self._keep_metadata = CheckToggle(20, 5)
        self._keep_metadata.setChecked(True)
        # Off by default: an exported photo is usually shared.
        self._keep_location = CheckToggle(20, 5)
        self._keep_metadata.toggled.connect(self._keep_location.setEnabled)

        block = QVBoxLayout()
        block.setSpacing(12)
        block.addLayout(
            self._build_toggle_row(self._keep_metadata, "Keep metadata", "Camera settings and date")
        )
        block.addLayout(
            self._build_toggle_row(
                self._keep_location, "Keep location", "Where the photo was taken"
            )
        )
        return block

    @staticmethod
    def _build_toggle_row(toggle: CheckToggle, title: str, description: str) -> QHBoxLayout:
        toggle.setAccessibleName(title)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(make_label(title))
        text.addWidget(make_label(description, "small"))

        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(toggle, 0, Qt.AlignmentFlag.AlignTop)
        row.addLayout(text, 1)
        return row

    def _build_footer(self) -> QFrame:
        cancel = make_button("Cancel", "outline", height=36)
        cancel.clicked.connect(self.reject)
        self._export_button.clicked.connect(self.accept)

        footer = QFrame()
        footer.setObjectName("panelFooter")
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(8)
        layout.addStretch(1)
        layout.addWidget(cancel)
        layout.addWidget(self._export_button)
        return footer
