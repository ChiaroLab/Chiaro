"""QGraphicsView canvas with zoom, pan, and before/after compare."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent, QPixmap, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import (
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
    QWidget,
)

_MIN_SCALE = 0.05
_MAX_SCALE = 32.0
_WHEEL_STEP = 1.25


class Canvas(QGraphicsView):
    """Display before/after preview pixmaps with fit, 100%, and zoom-to-cursor."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self._item = QGraphicsPixmapItem()
        self.scene().addItem(self._item)

        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(200, 200)

        self._before: QPixmap | None = None
        self._after: QPixmap | None = None
        self._showing_before = False
        self._fitted = False
        self._space_held = False
        self._last_size: tuple[int, int] | None = None

    def set_images(self, before: QPixmap, after: QPixmap) -> None:
        """Store before/after pixmaps and show the active one."""
        prev_size = self._last_size
        self._before = before
        self._after = after
        new_size = (after.width(), after.height())
        self._last_size = new_size
        self._apply_active_pixmap()
        if prev_size != new_size:
            self.fit_to_window()

    def clear_images(self) -> None:
        """Remove displayed images and reset navigation state."""
        self._before = None
        self._after = None
        self._showing_before = False
        self._fitted = False
        self._last_size = None
        self._item.setPixmap(QPixmap())
        self.resetTransform()
        self.scene().setSceneRect(0, 0, 0, 0)

    def fit_to_window(self) -> None:
        """Scale the image to fit the viewport while keeping aspect ratio."""
        if self._item.pixmap().isNull():
            return
        self._fitted = True
        self.fitInView(self._item, Qt.AspectRatioMode.KeepAspectRatio)

    def zoom_100(self) -> None:
        """Show the image at 1:1 (image pixel = device pixel)."""
        self._fitted = False
        self.resetTransform()

    def current_pixmap(self) -> QPixmap | None:
        """Return the pixmap currently shown on the item, if any."""
        pixmap = self._item.pixmap()
        if pixmap.isNull():
            return None
        return pixmap

    def transform_scale(self) -> float:
        """Return the current horizontal scale factor of the view transform."""
        return float(self.transform().m11())

    def _apply_active_pixmap(self) -> None:
        if self._showing_before:
            pixmap = self._before
        else:
            pixmap = self._after
        if pixmap is None or pixmap.isNull():
            self._item.setPixmap(QPixmap())
            return
        self._item.setPixmap(pixmap)
        self.scene().setSceneRect(self._item.boundingRect())

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 — Qt override
        if self._item.pixmap().isNull():
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = _WHEEL_STEP if delta > 0 else 1.0 / _WHEEL_STEP
        new_scale = self.transform_scale() * factor
        if new_scale < _MIN_SCALE or new_scale > _MAX_SCALE:
            return
        self._fitted = False
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.scale(factor, factor)
        event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 — Qt override
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_held = True
            self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            event.accept()
            return
        if event.key() == Qt.Key.Key_Backslash and not event.isAutoRepeat():
            if self._before is not None and self._after is not None:
                self._showing_before = True
                self._apply_active_pixmap()
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # noqa: N802 — Qt override
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_held = False
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            event.accept()
            return
        if event.key() == Qt.Key.Key_Backslash and not event.isAutoRepeat():
            if self._before is not None and self._after is not None:
                self._showing_before = False
                self._apply_active_pixmap()
            event.accept()
            return
        super().keyReleaseEvent(event)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 — Qt override
        super().resizeEvent(event)
        if self._fitted and not self._item.pixmap().isNull():
            self.fitInView(self._item, Qt.AspectRatioMode.KeepAspectRatio)
