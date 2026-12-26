"""Line icons from the PhotoAIEditor design, rendered through Qt's SVG renderer."""

from typing import Final

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# SVG path data on a 24x24 grid, copied from the design file.
_PATHS: Final[dict[str, str]] = {
    "open": ("M3.5 7.5a2 2 0 0 1 2-2h3.6l2 2h7.4a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"),
    "undo": "M9 14L4.5 9.5 9 5M4.5 9.5H15a4.5 4.5 0 0 1 0 9h-3",
    "redo": "M15 14l4.5-4.5L15 5M19.5 9.5H9a4.5 4.5 0 0 0 0 9h3",
    "minus": "M6 12h12",
    "plus": "M12 6v12M6 12h12",
    "export": (
        "M12 15V4M7.5 8.5L12 4l4.5 4.5M5 14v4.5A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5V14"
    ),
    "sparkle": (
        "M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9L12 17.5l-1.9-5.1L5 10.5l5.1-1.9z"
        "M18.5 15.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"
    ),
    "check": "M5 12.5l4.5 4.5L19 7.5",
    "chevron_right": "M9.5 6l6 6-6 6",
    "chevron_left": "M14.5 6l-6 6 6 6",
    "chevron_down": "M6 9.5l6 6 6-6",
    "image": (
        "M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v11a2.5 2.5 0 0 1-2.5 2.5h-11"
        "A2.5 2.5 0 0 1 4 17.5zM4 16l4.5-4.5 4 4 2.5-2.5L20 18M15.5 9h.01"
    ),
    "info": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18zM12 11v5M12 8h.01",
    "split": "M9 7l-5 5 5 5M15 7l5 5-5 5",
}

ICON_NAMES: Final[tuple[str, ...]] = tuple(_PATHS)


def icon_pixmap(name: str, color: QColor, size: int = 18, stroke: float = 1.6) -> QPixmap:
    """Render icon ``name`` as a ``size``-pixel pixmap; raise KeyError if unknown."""
    path = _PATHS[name]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path d="{path}" fill="none" stroke="{color.name()}" '
        f'stroke-opacity="{color.alphaF():.3f}" stroke-width="{stroke}" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))

    # Render at the screen's pixel ratio so icons stay crisp on high-DPI displays.
    app = QGuiApplication.instance()
    ratio = app.devicePixelRatio() if isinstance(app, QGuiApplication) else 1.0
    pixmap = QPixmap(round(size * ratio), round(size * ratio))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def icon(name: str, color: QColor, size: int = 18, stroke: float = 1.6) -> QIcon:
    """Return icon ``name`` as a QIcon; raise KeyError if unknown."""
    return QIcon(icon_pixmap(name, color, size, stroke))
