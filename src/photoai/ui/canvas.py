"""QGraphicsView canvas with zoom, pan, and before/after compare."""

from enum import Enum
from typing import Final

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
    QWidget,
)

from photoai.ui.icons import icon_pixmap
from photoai.ui.theme import qcolor

_MIN_SCALE = 0.05
_MAX_SCALE = 32.0
_WHEEL_STEP = 1.25

ZOOM_STEPS: Final = (0.25, 0.5, 1.0, 2.0, 4.0)
# Space left around the photo when it is fitted to the window.
_FIT_MARGIN: Final = 32
_SCALE_TOLERANCE: Final = 1e-6

_MIN_SPLIT: Final = 0.02
_MAX_SPLIT: Final = 0.98
_SPLIT_GRAB_DISTANCE: Final = 14
_SPLIT_HANDLE_RADIUS: Final = 19
_TAG_MARGIN: Final = 12

_SCAN_INTERVAL_MS: Final = 60
_SCAN_START: Final = 0.08
_SCAN_RANGE: Final = 0.84
_SCAN_STEP: Final = 0.016


class CompareMode(Enum):
    """Which version of the photo the canvas shows."""

    AFTER = "after"
    BEFORE = "before"
    SPLIT = "split"


class Canvas(QGraphicsView):
    """Display before/after preview pixmaps with fit, 100%, and zoom-to-cursor."""

    zoom_changed = Signal(float)  # screen pixels per photo pixel, 1.0 = 100%
    full_detail_wanted = Signal(bool)  # whether the zoom shows more than the preview holds

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self._item = QGraphicsPixmapItem()
        self.scene().addItem(self._item)

        # In split mode the "before" pixmap sits on top, clipped to the left part.
        self._before_clip = QGraphicsRectItem()
        self._before_clip.setPen(QPen(Qt.PenStyle.NoPen))
        self._before_clip.setFlag(QGraphicsItem.GraphicsItemFlag.ItemClipsChildrenToShape)
        self._before_clip.setVisible(False)
        self._before_item = QGraphicsPixmapItem(self._before_clip)
        self.scene().addItem(self._before_clip)

        self._configure_view()

        self._before: QPixmap | None = None
        self._after: QPixmap | None = None
        self._photo_scale = 1.0  # photo pixels per preview pixel
        self._full_before: QPixmap | None = None
        self._full_after: QPixmap | None = None
        self._wants_full_detail = False
        self._showing_before = False
        self._fitted = False
        self._space_held = False
        self._last_size: tuple[float, float] | None = None
        self._compare = CompareMode.AFTER
        self._split = 0.5
        self._dragging_split = False
        self._scan_tick = 0
        self._scan_timer = QTimer(self)
        self._scan_timer.setInterval(_SCAN_INTERVAL_MS)
        self._scan_timer.timeout.connect(self._advance_scan)

    def _configure_view(self) -> None:
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(200, 200)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setBackgroundBrush(qcolor("canvas"))
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # The foreground overlays are drawn in viewport coordinates, so a
        # scrolled blit of the old contents would smear them.
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.viewport().setMouseTracking(True)
        # A graphics view swallows drags by default; let file drops reach the window.
        self.setAcceptDrops(False)
        self.viewport().setAcceptDrops(False)

    def set_images(self, before: QPixmap, after: QPixmap, *, photo_scale: float = 1.0) -> None:
        """Store before/after previews and show the active one.

        ``photo_scale`` is the size of the photo relative to the previews.
        """
        prev_size = self._last_size
        self._before = before
        self._after = after
        self._drop_full_images()
        self._photo_scale = photo_scale
        new_size = (after.width() * photo_scale, after.height() * photo_scale)
        self._last_size = new_size
        self._apply_active_pixmap()
        if prev_size != new_size:
            self.fit_to_window()

    def set_full_images(self, before: QPixmap, after: QPixmap) -> None:
        """Show full-size versions of the current previews until the zoom needs them no more."""
        if not self._wants_full_detail:
            return
        self._full_before = before
        self._full_after = after
        self._apply_active_pixmap()

    def clear_images(self) -> None:
        """Remove displayed images and reset navigation state."""
        self._before = None
        self._after = None
        self._photo_scale = 1.0
        self._update_full_detail()
        self._showing_before = False
        self._fitted = False
        self._last_size = None
        self._item.setPixmap(QPixmap())
        self._update_split_overlay()
        self.resetTransform()
        self.scene().setSceneRect(0, 0, 0, 0)

    def fit_to_window(self) -> None:
        """Scale the image to fit the viewport while keeping aspect ratio."""
        if self._item.pixmap().isNull():
            return
        self._fitted = True
        self._apply_fit()

    def zoom_100(self) -> None:
        """Show the photo at 1:1 (photo pixel = screen pixel)."""
        self._fitted = False
        self._reset_scale(1.0)
        self._notify_zoom()

    def zoom_in(self) -> None:
        """Step up to the next preset zoom level."""
        if self._item.pixmap().isNull():
            return
        scale = self.transform_scale()
        target = next((s for s in ZOOM_STEPS if s > scale * (1 + _SCALE_TOLERANCE)), None)
        if target is not None:
            self._set_scale(target)

    def zoom_out(self) -> None:
        """Step down to the previous preset zoom level, stopping at fit."""
        if self._item.pixmap().isNull():
            return
        scale = self.transform_scale()
        lower = [s for s in ZOOM_STEPS if s < scale * (1 - _SCALE_TOLERANCE)]
        if lower and lower[-1] > self._fit_scale():
            self._set_scale(lower[-1])
        else:
            self.fit_to_window()

    def is_fitted(self) -> bool:
        """Return True while the image tracks the viewport size."""
        return self._fitted

    def current_pixmap(self) -> QPixmap | None:
        """Return the pixmap currently shown on the item, if any."""
        pixmap = self._item.pixmap()
        if pixmap.isNull():
            return None
        return pixmap

    def transform_scale(self) -> float:
        """Return the zoom in screen pixels per photo pixel; 1.0 is 100%."""
        return float(self.transform().m11()) * self.devicePixelRatioF()

    def compare_mode(self) -> CompareMode:
        """Return the active compare mode."""
        return self._compare

    def set_compare_mode(self, mode: CompareMode) -> None:
        """Show the edited photo, the original, or both side by side."""
        self._compare = mode
        self._dragging_split = False
        self._apply_active_pixmap()

    def split_position(self) -> float:
        """Fraction of the image width shown as "before" in split mode."""
        return self._split

    def set_split_position(self, fraction: float) -> None:
        """Move the split divider; the value is clamped to keep both sides visible."""
        self._split = min(_MAX_SPLIT, max(_MIN_SPLIT, fraction))
        self._update_split_overlay()

    def split_clip_rect(self) -> QRectF:
        """Scene rect of the "before" part in split mode (empty otherwise)."""
        if not self._before_clip.isVisible():
            return QRectF()
        return self._before_clip.rect()

    def is_scanning(self) -> bool:
        """Return True while the analysis scan overlay is animating."""
        return self._scan_timer.isActive()

    def set_scanning(self, scanning: bool) -> None:
        """Show or hide the dimmed scan-line overlay used while analyzing."""
        if scanning == self._scan_timer.isActive():
            return
        if scanning:
            self._scan_tick = 0
            self._scan_timer.start()
        else:
            self._scan_timer.stop()
        self.viewport().update()

    def _drop_full_images(self) -> None:
        self._full_before = None
        self._full_after = None

    def _shown_images(self) -> tuple[QPixmap | None, QPixmap | None, float]:
        """Return the best before and after images, and their scale in the scene."""
        if self._full_after is not None:
            return self._full_before, self._full_after, 1.0
        return self._before, self._after, self._photo_scale

    def _apply_active_pixmap(self) -> None:
        before, after, scale = self._shown_images()
        show_before = self._showing_before or self._compare is CompareMode.BEFORE
        pixmap = before if show_before else after
        if pixmap is None or pixmap.isNull():
            self._item.setPixmap(QPixmap())
            self._update_split_overlay()
            return
        self._item.setPixmap(pixmap)
        self._item.setScale(scale)
        self.scene().setSceneRect(self._item.sceneBoundingRect())
        self._update_split_overlay()

    def _update_split_overlay(self) -> None:
        before, _, scale = self._shown_images()
        visible = (
            self._compare is CompareMode.SPLIT
            and not self._showing_before
            and before is not None
            and not before.isNull()
            and not self._item.pixmap().isNull()
        )
        self._before_clip.setVisible(visible)
        if visible and before is not None:
            self._before_item.setPixmap(before)
            self._before_item.setScale(scale)
            width, height = (side * scale for side in before.size().toTuple())
            self._before_clip.setRect(0, 0, width * self._split, height)
        self.viewport().update()

    def _fit_scale(self) -> float:
        photo = self._item.sceneBoundingRect()
        viewport = self.viewport().size()
        available_width = max(1, viewport.width() - 2 * _FIT_MARGIN)
        available_height = max(1, viewport.height() - 2 * _FIT_MARGIN)
        logical_scale = min(available_width / photo.width(), available_height / photo.height())
        return logical_scale * self.devicePixelRatioF()

    def _reset_scale(self, target: float) -> None:
        logical_scale = target / self.devicePixelRatioF()
        self.resetTransform()
        self.scale(logical_scale, logical_scale)

    def _apply_fit(self) -> None:
        self._reset_scale(self._fit_scale())
        self.centerOn(self._item)
        self._notify_zoom()

    def _set_scale(self, target: float) -> None:
        factor = target / self.transform_scale()
        self._fitted = False
        # Button zoom has no pointer position, so keep the view centre fixed.
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.scale(factor, factor)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self._notify_zoom()

    def _update_full_detail(self) -> None:
        """Announce when the zoom starts or stops needing more pixels than the preview has."""
        reduced = self._photo_scale > 1.0 + _SCALE_TOLERANCE
        magnified = self.transform_scale() * self._photo_scale > 1.0 + _SCALE_TOLERANCE
        # A fitted photo shows the preview even on large screens: rendering everything at
        # full size after each edit would cost more than the small gain in sharpness.
        wanted = reduced and magnified and not self._fitted
        if wanted == self._wants_full_detail:
            return
        self._wants_full_detail = wanted
        if not wanted and self._full_after is not None:
            self._drop_full_images()
            self._apply_active_pixmap()
        self.full_detail_wanted.emit(wanted)

    def _notify_zoom(self) -> None:
        self._update_full_detail()
        self.zoom_changed.emit(self.transform_scale())
        self.viewport().update()

    def _advance_scan(self) -> None:
        self._scan_tick += 1
        self.viewport().update()

    def _image_rect_in_viewport(self) -> QRectF:
        return QRectF(self.mapFromScene(self._item.sceneBoundingRect()).boundingRect())

    def _divider_x(self) -> float | None:
        if not self._before_clip.isVisible():
            return None
        return float(self.mapFromScene(QPointF(self._before_clip.rect().right(), 0)).x())

    def _near_divider(self, x: float) -> bool:
        divider_x = self._divider_x()
        return divider_x is not None and abs(x - divider_x) <= _SPLIT_GRAB_DISTANCE

    def _set_split_from_x(self, x: float) -> None:
        width = self._item.sceneBoundingRect().width()
        if width <= 0:
            return
        scene_x = self.mapToScene(QPoint(round(x), 0)).x()
        self.set_split_position(scene_x / width)

    def drawForeground(  # noqa: N802 — Qt override
        self, painter: QPainter, rect: QRectF | QRect
    ) -> None:
        if self._item.pixmap().isNull():
            return
        image_rect = self._image_rect_in_viewport()
        # Keep tags and the handle on screen when the photo is larger than the view.
        visible = image_rect.intersected(QRectF(self.viewport().rect()))
        if visible.isEmpty():
            return

        painter.save()
        painter.resetTransform()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self._scan_timer.isActive():
            self._draw_scan(painter, visible)

        divider_x = self._divider_x()
        if divider_x is not None:
            self._draw_tag(painter, "Before", visible, Qt.AlignmentFlag.AlignLeft)
            self._draw_tag(painter, "After", visible, Qt.AlignmentFlag.AlignRight)
            self._draw_divider(painter, divider_x, visible)
        elif self._showing_before or self._compare is CompareMode.BEFORE:
            self._draw_tag(painter, "Before", visible, Qt.AlignmentFlag.AlignLeft)

        painter.restore()

    def _draw_tag(self, painter: QPainter, text: str, area: QRectF, side: Qt.AlignmentFlag) -> None:
        font = painter.font()
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(text) + 20
        height = metrics.height() + 10
        if side == Qt.AlignmentFlag.AlignLeft:
            left = area.left() + _TAG_MARGIN
        else:
            left = area.right() - _TAG_MARGIN - width
        tag = QRectF(left, area.top() + _TAG_MARGIN, width, height)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 153))
        painter.drawRoundedRect(tag, 6, 6)
        painter.setPen(QColor("white"))
        painter.drawText(tag, Qt.AlignmentFlag.AlignCenter, text)

    def _draw_divider(self, painter: QPainter, x: float, area: QRectF) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 51))
        painter.drawRect(QRectF(x - 2, area.top(), 4, area.height()))
        painter.setBrush(QColor("white"))
        painter.drawRect(QRectF(x - 1, area.top(), 2, area.height()))

        centre = QPointF(x, area.center().y())
        painter.setBrush(QColor(0, 0, 0, 60))
        painter.drawEllipse(
            centre + QPointF(0, 2), _SPLIT_HANDLE_RADIUS + 1, _SPLIT_HANDLE_RADIUS + 1
        )
        painter.setBrush(QColor("white"))
        painter.drawEllipse(centre, _SPLIT_HANDLE_RADIUS, _SPLIT_HANDLE_RADIUS)
        arrows = icon_pixmap("split", QColor("#1c1d1f"), 18, 2.0)
        painter.drawPixmap(QPointF(centre.x() - 9, centre.y() - 9), arrows)

    def _draw_scan(self, painter: QPainter, area: QRectF) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 46))
        painter.drawRect(area)
        progress = _SCAN_START + (self._scan_tick * _SCAN_STEP) % _SCAN_RANGE
        y = area.top() + progress * area.height()
        painter.setBrush(QColor(255, 255, 255, 40))
        painter.drawRect(QRectF(area.left(), y - 6, area.width(), 14))
        painter.setBrush(QColor(255, 255, 255, 230))
        painter.drawRect(QRectF(area.left(), y, area.width(), 2))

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
        self._notify_zoom()
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 — Qt override
        # Space-drag panning wins over grabbing the divider.
        grab = (
            event.button() == Qt.MouseButton.LeftButton
            and not self._space_held
            and self._near_divider(event.position().x())
        )
        if not grab:
            super().mousePressEvent(event)
            return
        self._dragging_split = True
        self._set_split_from_x(event.position().x())
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 — Qt override
        if self._dragging_split:
            self._set_split_from_x(event.position().x())
            event.accept()
            return
        if self._near_divider(event.position().x()) and not self._space_held:
            self.viewport().setCursor(Qt.CursorShape.SizeHorCursor)
        elif not self._space_held:
            self.viewport().unsetCursor()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 — Qt override
        if self._dragging_split and event.button() == Qt.MouseButton.LeftButton:
            self._dragging_split = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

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
            self._apply_fit()
