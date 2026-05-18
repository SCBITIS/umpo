from __future__ import annotations

from typing import Dict, Mapping, Sequence, Tuple

import cv2
import numpy as np
from PyQt6.QtCore import Qt, QPoint, QPointF, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QPolygon, QWheelEvent, QMouseEvent
from PyQt6.QtWidgets import QLabel

from ...core.domain.models import Detection

_CLASS_RU = {"Bolt": "Bolt", "Nut": "Nut", "Washer": "Washer"}
_RED = QColor("#E05555")
_PURPLE = QColor("#9955DD")
_CALIBRATED = QColor("#3dba6f")


class VideoLabel(QLabel):
    """
    Widget for displaying the camera frame with OBB overlays.
    Supports zoom (mouse wheel) and pan (LMB drag).
    Zoom/pan affect display only, not detection.
    """

    detection_clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(640, 360)
        self.setText("Камера не подключена")
        self._pixmap: QPixmap | None = None
        self._detections: list[Detection] = []
        self._matches: Mapping[str, Tuple[str, ...]] = {}
        self._cat_colors: Dict[str, QColor] = {}
        self._cat_names: Dict[str, str] = {}

        # Zoom / Pan state (display only)
        self._zoom: float = 1.0
        self._pan_offset: QPointF = QPointF(0.0, 0.0)
        self._drag_start: QPoint | None = None
        self._drag_pan_start: QPointF = QPointF(0.0, 0.0)
        self._press_pos: QPoint | None = None
        self._display_ox = 0
        self._display_oy = 0
        self._display_sx = 1.0
        self._display_sy = 1.0
        self.setMouseTracking(True)

    def set_frame(
        self,
        frame_bgr: np.ndarray,
        detections: Sequence[Detection] | None = None,
        matches: Mapping[str, Tuple[str, ...]] | None = None,
        cat_colors: Dict[str, Tuple[int, int, int]] | None = None,
        cat_names: Dict[str, str] | None = None,
    ) -> None:
        if frame_bgr is None or frame_bgr.size == 0:
            self.clear_frame()
            return
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        img = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        self._pixmap = QPixmap.fromImage(img)
        self._detections = list(detections or [])
        self._matches = matches or {}
        self._cat_colors = {}
        for cid, bgr in (cat_colors or {}).items():
            b, g, r = bgr
            self._cat_colors[cid] = QColor(r, g, b)
        self._cat_names = dict(cat_names or {})
        self.setText("")
        self.update()

    def clear_frame(self) -> None:
        self._pixmap = None
        self._detections = []
        self._matches = {}
        self.setText("Камера не подключена")
        self.update()

    def reset_view(self) -> None:
        self._zoom = 1.0
        self._pan_offset = QPointF(0.0, 0.0)
        self.update()

    # ------------------------------------------------------------------ #
    #  Zoom / Pan events                                                   #
    # ------------------------------------------------------------------ #

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._pixmap is None:
            return
        delta = event.angleDelta().y()
        factor = 1.15 if delta > 0 else 1.0 / 1.15
        new_zoom = max(1.0, min(10.0, self._zoom * factor))
        if new_zoom == self._zoom:
            return
        # Keep the point under the cursor fixed during zoom.
        # pan_offset is a shift from the widget center.
        # cursor relative to widget center:
        pos = event.position()
        cx = self.width() / 2.0
        cy = self.height() / 2.0
        px = pos.x() - cx
        py = pos.y() - cy
        ratio = new_zoom / self._zoom
        self._pan_offset = QPointF(
            px * (1.0 - ratio) + self._pan_offset.x() * ratio,
            py * (1.0 - ratio) + self._pan_offset.y() * ratio,
        )
        self._zoom = new_zoom
        self._clamp_pan()
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.pos()
            if self._zoom > 1.0:
                self._drag_start = event.pos()
                self._drag_pan_start = QPointF(self._pan_offset)
                self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_start is not None:
            delta = event.pos() - self._drag_start
            self._pan_offset = QPointF(
                self._drag_pan_start.x() + delta.x(),
                self._drag_pan_start.y() + delta.y(),
            )
            self._clamp_pan()
            self.update()
        elif self._zoom > 1.0:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if (
                self._press_pos is not None
                and self._drag_start is None
                and (event.pos() - self._press_pos).manhattanLength() < 8
            ):
                det_id = self._hit_test_detection(event.pos())
                if det_id:
                    self.detection_clicked.emit(det_id)
            self._drag_start = None
            self._press_pos = None
            self.setCursor(
                Qt.CursorShape.OpenHandCursor
                if self._zoom > 1.0
                else Qt.CursorShape.ArrowCursor
            )

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        self.reset_view()

    def _clamp_pan(self) -> None:
        if self._pixmap is None:
            return
        sw = self.width()
        sh = self.height()
        img_w = self._pixmap.width()
        img_h = self._pixmap.height()
        scale_base = min(sw / max(1, img_w), sh / max(1, img_h))
        disp_w = img_w * scale_base * self._zoom
        disp_h = img_h * scale_base * self._zoom
        max_px = max(0.0, (disp_w - sw) / 2.0)
        max_py = max(0.0, (disp_h - sh) / 2.0)
        ox = max(-max_px, min(max_px, self._pan_offset.x()))
        oy = max(-max_py, min(max_py, self._pan_offset.y()))
        self._pan_offset = QPointF(ox, oy)

    # ------------------------------------------------------------------ #
    #  Paint                                                               #
    # ------------------------------------------------------------------ #

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._pixmap is None:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        sw = self.width()
        sh = self.height()
        img_w = self._pixmap.width()
        img_h = self._pixmap.height()

        # Base fit-to-widget scale
        scale_base = min(sw / max(1, img_w), sh / max(1, img_h))
        disp_w = int(img_w * scale_base * self._zoom)
        disp_h = int(img_h * scale_base * self._zoom)

        scaled = self._pixmap.scaled(
            disp_w, disp_h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        # Draw centered + pan offset
        ox = int((sw - disp_w) / 2 + self._pan_offset.x())
        oy = int((sh - disp_h) / 2 + self._pan_offset.y())
        self._display_ox = ox
        self._display_oy = oy
        self._display_sx = disp_w / max(1, img_w)
        self._display_sy = disp_h / max(1, img_h)
        painter.drawPixmap(ox, oy, scaled)

        # Zoom hint
        if self._zoom > 1.01:
            painter.setPen(QPen(QColor(255, 255, 255, 200), 1))
            painter.drawText(8, 20, f"x{self._zoom:.1f}  (двойной клик - сброс)")

        if not self._detections:
            painter.end()
            return

        sx = disp_w / max(1, img_w)
        sy = disp_h / max(1, img_h)

        for det in self._detections:
            self._draw_detection(painter, det, ox, oy, sx, sy)

        painter.end()

    def _draw_detection(
        self,
        painter: QPainter,
        det: Detection,
        ox: int, oy: int, sx: float, sy: float,
    ) -> None:
        matched = self._matches.get(det.id, tuple())

        if not matched:
            color = _RED
        elif len(matched) == 1:
            color = self._cat_colors.get(matched[0], _CALIBRATED)
        else:
            color = _PURPLE

        pen = QPen(color, 2)
        painter.setPen(pen)

        polygon = QPolygon([
            QPoint(int(ox + p[0] * sx), int(oy + p[1] * sy))
            for p in det.points
        ])
        painter.drawPolygon(polygon)

        label = self._build_label(det, matched)
        p0 = polygon.point(0)
        painter.setPen(QPen(color, 1))
        painter.drawText(p0.x() + 4, p0.y() - 4, label)

    def _build_label(self, det: Detection, matched: Tuple[str, ...]) -> str:
        cls = _CLASS_RU.get(det.class_name, det.class_name)
        if not matched:
            cat = "---"
        elif len(matched) == 1:
            cat = self._cat_names.get(matched[0], "")
        else:
            cat = "/".join(self._cat_names.get(c, c) for c in matched)

        meas = det.measurements
        if det.class_name in ("Nut", "Washer"):
            if "outer_diameter_mm" in meas:
                dims = f" | D_out={meas['outer_diameter_mm']:.1f}"
                if "inner_diameter_mm" in meas:
                    dims += f" D_in={meas['inner_diameter_mm']:.1f}"
            else:
                dims = ""
        elif "length_mm" in meas and "width_mm" in meas:
            dims = f" | L={meas['length_mm']:.1f} W={meas['width_mm']:.1f}"
        else:
            dims = ""

        return f"{cls}: {cat}{dims}"

    def _hit_test_detection(self, widget_pos: QPoint) -> str | None:
        if not self._detections or self._pixmap is None:
            return None
        wx, wy = widget_pos.x(), widget_pos.y()
        for det in reversed(self._detections):
            pts = [
                (
                    self._display_ox + p[0] * self._display_sx,
                    self._display_oy + p[1] * self._display_sy,
                )
                for p in det.points
            ]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if min(xs) <= wx <= max(xs) and min(ys) <= wy <= max(ys):
                return det.id
        return None
