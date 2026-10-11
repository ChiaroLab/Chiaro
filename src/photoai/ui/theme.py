"""Warm studio theme: colour tokens, stylesheet, and the bundled Figtree font."""

from importlib.resources import as_file, files
from string import Template
from typing import Final

from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from photoai.log import get_logger

FONT_FAMILY: Final = "Figtree"
BASE_FONT_PX: Final = 13

# Static weights rather than the variable font: Qt registers only the variable
# file's default (Light) instance, so every weight would render the same.
_FONT_FILES: Final = (
    "Figtree-Regular.ttf",
    "Figtree-Medium.ttf",
    "Figtree-SemiBold.ttf",
    "Figtree-Bold.ttf",
)

# (red, green, blue, alpha), alpha in 0..255. Values come from the "Warm studio"
# theme of the PhotoAIEditor design; its oklch colours are converted to sRGB
# because Qt style sheets cannot parse oklch.
TOKENS: Final[dict[str, tuple[int, int, int, int]]] = {
    "bar": (0x1D, 0x1A, 0x17, 255),
    "canvas": (0x14, 0x12, 0x10, 255),
    "panel": (0x23, 0x1F, 0x1C, 255),
    "card": (0x2C, 0x28, 0x24, 255),
    "card2": (0x37, 0x32, 0x2D, 255),
    "skel": (0x36, 0x30, 0x2B, 255),
    "line": (255, 236, 214, 18),
    "line2": (255, 236, 214, 38),
    "hover": (255, 236, 214, 15),
    "text": (0xF1, 0xEB, 0xE4, 255),
    "text2": (0xB8, 0xAD, 0xA1, 255),
    "text3": (0x9A, 0x8E, 0x81, 255),
    "accent": (0xF0, 0xA6, 0x46, 255),
    "onAccent": (0x24, 0x18, 0x0A, 255),
    "selBg": (0xF0, 0xA6, 0x46, 43),
    "selText": (0xFB, 0xC2, 0x7B, 255),
    "track": (0x44, 0x3D, 0x37, 255),
    "fill": (0xDA, 0xCF, 0xC3, 255),
    "thumb": (0xF6, 0xEF, 0xE7, 255),
    "thumbEdge": (0, 0, 0, 102),
    "ring": (0xF3, 0xAE, 0x58, 255),
    "scrim": (10, 8, 6, 148),
}

logger = get_logger(__name__)


def qcolor(name: str) -> QColor:
    """Return the theme colour ``name``; raise KeyError for an unknown token."""
    red, green, blue, alpha = TOKENS[name]
    return QColor(red, green, blue, alpha)


def build_stylesheet() -> str:
    """Return the application style sheet with every token substituted."""
    template = files("photoai.ui").joinpath("assets", "theme.qss").read_text(encoding="utf-8")
    values = {name: qcolor(name).name(QColor.NameFormat.HexArgb) for name in TOKENS}
    values["font_family"] = FONT_FAMILY
    # substitute() raises on an unknown placeholder, so a typo in the QSS fails loudly.
    return Template(template).substitute(values)


def load_fonts() -> bool:
    """Register the bundled fonts; return False when the system font is the fallback."""
    if FONT_FAMILY in QFontDatabase.families():
        return True
    fonts_dir = files("photoai.ui").joinpath("assets", "fonts")
    loaded = True
    for file_name in _FONT_FILES:
        with as_file(fonts_dir.joinpath(file_name)) as path:
            if QFontDatabase.addApplicationFont(str(path)) == -1:
                logger.warning("Could not load bundled font %s; using the system font", file_name)
                loaded = False
    return loaded


def app_icon() -> QIcon:
    """Return the Chiaro logo (design 2b, before/after) as a scalable window icon."""
    with as_file(files("photoai.ui").joinpath("assets", "logo.svg")) as path:
        # QIcon reads and rasterizes the SVG immediately, so the temp path may go away.
        return QIcon(str(path))


def build_palette() -> QPalette:
    """Return a palette matching the theme.

    Stock Qt dialogs (file picker, message boxes) take their backgrounds from
    the palette, not from the style sheet; without this they would show the
    theme's light text on a light system background.
    """
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: "panel",
        QPalette.ColorRole.WindowText: "text",
        QPalette.ColorRole.Base: "card",
        QPalette.ColorRole.AlternateBase: "card2",
        QPalette.ColorRole.Text: "text",
        QPalette.ColorRole.Button: "card",
        QPalette.ColorRole.ButtonText: "text",
        QPalette.ColorRole.ToolTipBase: "card2",
        QPalette.ColorRole.ToolTipText: "text",
        QPalette.ColorRole.PlaceholderText: "text3",
        QPalette.ColorRole.Highlight: "accent",
        QPalette.ColorRole.HighlightedText: "onAccent",
        QPalette.ColorRole.Link: "accent",
    }
    for role, token in roles.items():
        palette.setColor(role, qcolor(token))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(QPalette.ColorGroup.Disabled, role, qcolor("text3"))
    return palette


def apply_theme(app: QApplication) -> None:
    """Install the style, palette, font and style sheet on the application."""
    load_fonts()
    # Fusion honours the palette on every platform; native styles may ignore it.
    app.setStyle("Fusion")
    app.setPalette(build_palette())
    font = QFont(FONT_FAMILY)
    font.setPixelSize(BASE_FONT_PX)
    app.setFont(font)
    app.setStyleSheet(build_stylesheet())


def set_style_property(widget: QWidget, name: str, value: object) -> None:
    """Set a dynamic property and re-polish so property selectors re-evaluate."""
    widget.setProperty(name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
