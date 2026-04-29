from __future__ import annotations

import cv2
import numpy as np
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)

from ...core.services.calibration_service import CalibrationService
from ...infra.sources.camera_source import CameraSource


class CalibrationDialog(QDialog):
    """
    Модальный диалог калибровки.

    Показывает живой кадр, ищет белый квадрат 50×50мм
    через CalibrationService (обёртка над src/measure.find_reference_square).
    Кнопка «Подтвердить» активна только когда квадрат стабильно найден.
    """

    def __init__(
        self,
        camera: CameraSource,
        calibration_service: CalibrationService,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Калибровка")
        self.setMinimumSize(720, 520)
        # Нельзя закрыть крестиком до успешной калибровки
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)

        self._camera = camera
        self._cal_svc = calibration_service
        self._mm_per_px: float = 0.0
        self._confirmed = False

        self._build_ui()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(60)  # ~16 fps достаточно для калибровки

    # ------------------------------------------------------------------ #
    #  UI                                                                  #
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        hint = QLabel(
            "Положите белый калибровочный квадрат (50×50 мм) в поле зрения камеры.\n"
            "Когда квадрат будет найден — кнопка «Подтвердить» станет активной."
        )
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(hint)

        self._video = QLabel()
        self._video.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._video.setMinimumSize(640, 360)
        self._video.setStyleSheet("border: 1px solid #C8C0B8; border-radius: 5px; background: #1A1A1A;")
        root.addWidget(self._video, 1)

        self._status = QLabel("Ищу квадрат...")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setStyleSheet("font-size: 14px; font-weight: 600; padding: 6px;")
        root.addWidget(self._status)

        btn_row = QHBoxLayout()
        self._btn_confirm = QPushButton("Подтвердить")
        self._btn_confirm.setObjectName("primary")
        self._btn_confirm.setEnabled(False)
        self._btn_confirm.clicked.connect(self._confirm)

        self._btn_skip = QPushButton("Пропустить (без калибровки)")
        self._btn_skip.clicked.connect(self._skip)

        btn_row.addStretch()
        btn_row.addWidget(self._btn_confirm)
        btn_row.addWidget(self._btn_skip)
        root.addLayout(btn_row)

    # ------------------------------------------------------------------ #
    #  Логика                                                              #
    # ------------------------------------------------------------------ #

    def _tick(self) -> None:
        frame = self._camera.get_frame()
        if frame is None:
            self._status.setText("Ожидание кадра с камеры…")
            self._status.setStyleSheet(
                "font-size: 14px; font-weight: 600; padding: 6px; color: #888888;"
            )
            return

        result = self._cal_svc.try_calibrate(frame)

        if result.ok and result.box is not None:
            # Рисуем подсветку квадрата
            display = frame.copy()
            pts = np.round(result.box).astype(np.int32).reshape((-1, 1, 2))
            cv2.polylines(display, [pts], isClosed=True, color=(0, 220, 220), thickness=2)
            cv2.putText(
                display,
                f"мм/пкс = {result.mm_per_px:.4f}",
                (10, 34),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 220, 220),
                2,
                cv2.LINE_AA,
            )
            self._mm_per_px = result.mm_per_px
            self._btn_confirm.setEnabled(True)
            self._status.setText(f"✓ Квадрат найден! мм/пкс = {result.mm_per_px:.5f}")
            self._status.setStyleSheet(
                "font-size: 14px; font-weight: 600; padding: 6px; color: #2A8A4A;"
            )
        else:
            display = frame
            self._btn_confirm.setEnabled(False)
            self._status.setText("Квадрат не найден — поместите его в кадр")
            self._status.setStyleSheet(
                "font-size: 14px; font-weight: 600; padding: 6px; color: #AA3333;"
            )

        self._show_frame(display)

    def _show_frame(self, frame_bgr: np.ndarray) -> None:
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        img = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        pix = QPixmap.fromImage(img).scaled(
            self._video.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._video.setPixmap(pix)

    def _confirm(self) -> None:
        self._timer.stop()
        self._confirmed = True
        self.accept()

    def _skip(self) -> None:
        self._timer.stop()
        self._confirmed = False
        self.accept()

    def closeEvent(self, event) -> None:
        self._timer.stop()
        super().closeEvent(event)

    # ------------------------------------------------------------------ #
    #  Публичный результат                                                 #
    # ------------------------------------------------------------------ #

    @property
    def mm_per_px(self) -> float:
        """Возвращает 0.0 если пользователь пропустил калибровку."""
        return self._mm_per_px if self._confirmed else 0.0
