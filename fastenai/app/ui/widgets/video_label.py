from __future__ import annotations

from typing import Iterable, Mapping

import cv2
import numpy as np
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QLabel

from ....core.domain.models import Detection


class VideoLabel(QLabel):
    """Виджет кадра камеры с отрисовкой OBB и подписей."""

    _CATEGORIZED = QColor("#3dba6f")
    _UNCATEGORIZED = QColor("#e05555")
    _MULTI = QColor("#9f77dd")
    _ZONE_WARNING = QColor(232, 166, 58, 90)
    _ZONE_ERROR = QColor(224, 85, 85, 90)
    _CLASS_NAME_RU = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(960, 540)
        self._pixmap: QPixmap | None = None
        self._scaled_rect: tuple[int, int, int, int] | None = None
        self._detections: list[Detection] = []
        self._matches: Mapping[str, tuple[str, ...]] = {}
        self._category_names: Mapping[str, str] = {}
        self._zones: list[dict] = []
        self.clear_frame()

    def clear_frame(self) -> None:
        self._pixmap = None
        self._scaled_rect = None
        self._detections = []
        self._matches = {}
        self._category_names = {}
        self._zones = []
        self.setText("Камера не подключена")
        self.update()

    def set_problem_zones(self, zones: list[dict]) -> None:
        """Принимает зоны вида {'rect': (x,y,w,h), 'type': 'warning|error'} в координатах исходного кадра."""
        self._zones = zones
        self.update()

    def set_frame(
        self,
        frame: np.ndarray,
        detections: Iterable[Detection],
        matches: Mapping[str, tuple[str, ...]] | None = None,
        category_names: Mapping[str, str] | None = None,
    ) -> None:
        if frame is None or frame.size == 0:
            self.clear_frame()
            return

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        bytes_per_line = w * 3
        image = QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888).copy()
        self._pixmap = QPixmap.fromImage(image)
        self._detections = list(detections)
        self._matches = matches or {}
        self._category_names = category_names or {}
        self.setText("")
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if self._pixmap is None:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        scaled = self._pixmap.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)
        self._scaled_rect = (x, y, scaled.width(), scaled.height())

        sx = scaled.width() / max(1, self._pixmap.width())
        sy = scaled.height() / max(1, self._pixmap.height())

        self._paint_problem_zones(painter, x, y, sx, sy)
        for det in self._detections:
            self._paint_detection(painter, det, x, y, sx, sy)

    def _paint_problem_zones(self, painter: QPainter, offset_x: int, offset_y: int, sx: float, sy: float) -> None:
        for zone in self._zones:
            rect = zone.get("rect")
            if not rect or len(rect) != 4:
                continue
            color = self._ZONE_WARNING if zone.get("type") == "warning" else self._ZONE_ERROR
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(color))
            x, y, w, h = rect
            painter.drawRect(
                int(offset_x + x * sx),
                int(offset_y + y * sy),
                int(w * sx),
                int(h * sy),
            )

    def _paint_detection(self, painter: QPainter, det: Detection, offset_x: int, offset_y: int, sx: float, sy: float) -> None:
        points = getattr(det, "obb_points", None) or list(det.points)
        if len(points) != 4:
            return

        matched = self._matches.get(det.id, tuple())
        if len(matched) == 0:
            color = self._UNCATEGORIZED
        elif len(matched) == 1:
            color = self._CATEGORIZED
        else:
            color = self._MULTI

        pen = QPen(color, 2)
        painter.setPen(pen)
        polygon = [
            QPoint(int(offset_x + p[0] * sx), int(offset_y + p[1] * sy))
            for p in points
        ]
        painter.drawPolygon(*polygon)

        label = self._build_label(det, matched)
        painter.setPen(QPen(color, 1))
        painter.drawText(polygon[0].x() + 4, polygon[0].y() - 4, label)

    def _build_label(self, det: Detection, matched: tuple[str, ...]) -> str:
        if len(matched) == 1:
            category = self._category_names.get(matched[0], matched[0])
        elif len(matched) > 1:
            category = "НЕСКОЛЬКО"
        else:
            category = "БЕЗ КАТЕГОРИИ"
        length = det.measurements.get("length_mm")
        width = det.measurements.get("width_mm")
        class_name = self._CLASS_NAME_RU.get(det.class_name, det.class_name)
        if length is None or width is None:
            return f"{class_name} {category}"
        return f"{class_name} {category} | {length:.1f}x{width:.1f}мм"
