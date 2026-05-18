from __future__ import annotations

from typing import Dict, Optional

import cv2
import numpy as np
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ...core.domain.debug_info import DetectionDebugInfo, FrameDebugInfo
from ...core.domain.models import SessionState


def _short_id(det_id: str) -> str:
    return det_id[:8]


def _format_dims(det: DetectionDebugInfo) -> str:
    m = det.measurements
    if det.class_name == "Bolt":
        if "length_mm" in m and "width_mm" in m:
            return f"L={m['length_mm']:.1f} W={m['width_mm']:.1f}"
        if "length_px" in m and "width_px" in m:
            return f"L={m['length_px']:.0f}px W={m['width_px']:.0f}px"
    elif det.class_name in ("Nut", "Washer"):
        parts = []
        if "outer_diameter_mm" in m:
            parts.append(f"D_out={m['outer_diameter_mm']:.1f}")
        elif "outer_diameter_px" in m:
            parts.append(f"D_out={m['outer_diameter_px']:.0f}px")
        if "inner_diameter_mm" in m:
            parts.append(f"D_in={m['inner_diameter_mm']:.1f}")
        elif "inner_diameter_px" in m:
            parts.append(f"D_in={m['inner_diameter_px']:.0f}px")
        return " ".join(parts) if parts else "—"
    return "—"


def _format_status(det: DetectionDebugInfo, cat_names: Dict[str, str]) -> str:
    if not det.matched_category_ids:
        return "не категоризирован"
    if len(det.matched_category_ids) > 1:
        names = [cat_names.get(c, c) for c in det.matched_category_ids]
        return "tie: " + ", ".join(names)
    return cat_names.get(det.matched_category_ids[0], det.matched_category_ids[0])


class SizeDebugPanel(QWidget):
    """Панель отладки типоразмеров: таблица детекций + детали правил + ROI."""

    pause_changed = pyqtSignal(bool)
    step_requested = pyqtSignal()

    def __init__(self, state: SessionState, parent=None) -> None:
        super().__init__(parent)
        self._state = state
        self._frame_debug: Optional[FrameDebugInfo] = None
        self._det_by_row: list[str] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        toolbar = QHBoxLayout()
        self._chk_pause = QCheckBox("Пауза")
        self._chk_pause.toggled.connect(self.pause_changed.emit)

        self._btn_step = QPushButton("Следующий кадр")
        self._btn_step.setEnabled(False)
        self._btn_step.clicked.connect(self.step_requested.emit)

        self._lbl_cal = QLabel("мм/пкс: —")
        self._lbl_cal.setObjectName("hint")

        toolbar.addWidget(self._chk_pause)
        toolbar.addWidget(self._btn_step)
        toolbar.addStretch()
        toolbar.addWidget(self._lbl_cal)
        root.addLayout(toolbar)

        splitter = QSplitter(Qt.Orientation.Vertical)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["ID", "Класс", "Conf", "Измерения", "Статус", "Изм."]
        )
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.itemSelectionChanged.connect(self._on_row_selected)
        splitter.addWidget(self._table)

        bottom = QSplitter(Qt.Orientation.Horizontal)

        self._details = QTextEdit()
        self._details.setReadOnly(True)
        self._details.setFontFamily("Consolas")
        bottom.addWidget(self._details)

        roi_wrap = QVBoxLayout()
        roi_lbl = QLabel("ROI (гайка/шайба)")
        roi_lbl.setObjectName("hint")
        self._roi_preview = QLabel("Нет ROI")
        self._roi_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._roi_preview.setMinimumSize(200, 200)
        self._roi_preview.setStyleSheet(
            "background: #1a1a1a; color: #888; border-radius: 4px;"
        )
        roi_wrap.addWidget(roi_lbl)
        roi_wrap.addWidget(self._roi_preview, 1)
        roi_widget = QWidget()
        roi_widget.setLayout(roi_wrap)
        bottom.addWidget(roi_widget)

        splitter.addWidget(bottom)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        root.addWidget(splitter, 1)

        self._chk_pause.toggled.connect(self._btn_step.setEnabled)

    def update_frame(self, info: FrameDebugInfo) -> None:
        self._frame_debug = info
        if self._state.mm_per_px > 0:
            self._lbl_cal.setText(f"мм/пкс = {self._state.mm_per_px:.5f}")
        else:
            self._lbl_cal.setText("мм/пкс: не откалибровано")

        cat_names = {c.id: c.name for c in self._state.categories}
        selected_id = self._selected_detection_id()

        self._table.setRowCount(0)
        self._det_by_row.clear()

        for det in info.detections:
            row = self._table.rowCount()
            self._table.insertRow(row)
            self._det_by_row.append(det.detection_id)

            meas_status = "OK" if det.measure_ok else "FAIL"
            items = [
                _short_id(det.detection_id),
                det.class_name,
                f"{det.confidence:.2f}",
                _format_dims(det),
                _format_status(det, cat_names),
                meas_status,
            ]
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                if col == 5 and not det.measure_ok:
                    item.setForeground(Qt.GlobalColor.red)
                self._table.setItem(row, col, item)

        if selected_id:
            self.select_detection(selected_id)

    def select_detection(self, detection_id: str) -> None:
        for row, det_id in enumerate(self._det_by_row):
            if det_id == detection_id:
                self._table.selectRow(row)
                return

    def _selected_detection_id(self) -> Optional[str]:
        rows = self._table.selectionModel().selectedRows()
        if not rows:
            return None
        row = rows[0].row()
        if 0 <= row < len(self._det_by_row):
            return self._det_by_row[row]
        return None

    def _on_row_selected(self) -> None:
        det_id = self._selected_detection_id()
        if det_id is None or self._frame_debug is None:
            self._details.clear()
            self._roi_preview.setText("Нет ROI")
            self._roi_preview.setPixmap(QPixmap())
            return

        det = next(
            (d for d in self._frame_debug.detections if d.detection_id == det_id),
            None,
        )
        if det is None:
            return
        self._show_detection_details(det)

    def _show_detection_details(self, det: DetectionDebugInfo) -> None:
        lines = [
            f"ID: {det.detection_id}",
            f"Класс: {det.class_name}  conf={det.confidence:.3f}",
            f"Измерение: {'OK' if det.measure_ok else 'FAIL'} — {det.measure_note}",
            "",
            "Проверка шаблонов (enabled, тот же класс):",
            "─" * 48,
        ]

        for chk in det.rule_checks:
            mark = "✓" if chk.passed else "✗"
            lines.append(f"{mark} [{chk.category_name}]")
            lines.append(f"   {chk.rule_summary}")
            lines.append(f"   distance={chk.distance:.3f}")
            for r in chk.reasons:
                lines.append(f"   · {r}")
            lines.append("")

        if det.matched_category_ids:
            lines.append(f"Итог: {', '.join(det.matched_category_ids)}")
        else:
            lines.append("Итог: не попал ни в один шаблон")

        self._details.setPlainText("\n".join(lines))

        if det.roi_debug_bgr is not None:
            self._set_roi_image(det.roi_debug_bgr)
        else:
            self._roi_preview.setText("Нет ROI (болт или нет debug-кадра)")
            self._roi_preview.setPixmap(QPixmap())

    def _set_roi_image(self, bgr: np.ndarray) -> None:
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        img = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        pix = QPixmap.fromImage(img)
        scaled = pix.scaled(
            self._roi_preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._roi_preview.setPixmap(scaled)
        self._roi_preview.setText("")
