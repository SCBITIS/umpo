from __future__ import annotations

from typing import Dict, Mapping, Sequence, Tuple

import cv2
import numpy as np
from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QPolygon
from PyQt6.QtWidgets import QLabel

from ...core.domain.models import Detection

_CLASS_RU = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}
_RED = QColor("#E05555")
_PURPLE = QColor("#9955DD")
_CALIBRATED = QColor("#3dba6f")


class VideoLabel(QLabel):
    """
    Виджет для отображения кадра камеры с нарисованными OBB.
    Рисует поверх кадра через paintEvent (не модифицирует numpy array).
    """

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
        # Конвертируем BGR tuple → QColor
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

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._pixmap is None:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        scaled = self._pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        ox = (self.width() - scaled.width()) // 2
        oy = (self.height() - scaled.height()) // 2
        painter.drawPixmap(ox, oy, scaled)

        if not self._detections:
            painter.end()
            return

        sx = scaled.width() / max(1, self._pixmap.width())
        sy = scaled.height() / max(1, self._pixmap.height())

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
            cat = "—"
        elif len(matched) == 1:
            cat = self._cat_names.get(matched[0], "")
        else:
            cat = "/".join(self._cat_names.get(c, c) for c in matched)

        meas = det.measurements
        if "length_mm" in meas and "width_mm" in meas:
            dims = f" | L={meas['length_mm']:.1f} W={meas['width_mm']:.1f}"
        elif "outer_diameter_mm" in meas:
            dims = f" | D_out={meas['outer_diameter_mm']:.1f}"
            if "inner_diameter_mm" in meas:
                dims += f" D_in={meas['inner_diameter_mm']:.1f}"
        else:
            dims = ""

        return f"{cls}: {cat}{dims}"
