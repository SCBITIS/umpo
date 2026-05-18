from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ...core.services.calibration_service import CalibrationService
from ...infra.sources.camera_settings_store import load as load_uvc_settings
from ...infra.sources.camera_settings_store import save as save_uvc_settings
from ...infra.sources.camera_uvc import CameraUvcSettings


@dataclass
class _CalibTick:
    frame: np.ndarray
    display: np.ndarray
    ok: bool
    mm_per_px: float


class _CalibWorker(QThread):
    """
    Background thread: reads frames from the camera and runs calibration detection.
    Emits tick signal with result so the main thread only renders.
    """

    tick = pyqtSignal(object)   # _CalibTick

    def __init__(self, camera, cal_svc, interval_ms: int = 60, parent=None):
        super().__init__(parent)
        self._camera = camera
        self._cal_svc = cal_svc
        self._interval_ms = interval_ms
        self._running = True

    def stop(self):
        self._running = False

    def run(self):
        import time
        while self._running:
            t0 = time.perf_counter()

            frame = self._camera.get_frame()
            if frame is None:
                self.msleep(self._interval_ms)
                continue

            try:
                result = self._cal_svc.try_calibrate(frame)
            except Exception:
                result = None

            if result is not None and result.ok and result.box is not None:
                display = frame.copy()
                pts = np.round(result.box).astype(np.int32).reshape((-1, 1, 2))
                cv2.polylines(display, [pts], isClosed=True, color=(0, 220, 220), thickness=2)
                cv2.putText(
                    display,
                    f"mm/px = {result.mm_per_px:.4f}",
                    (10, 34),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 220, 220),
                    2,
                    cv2.LINE_AA,
                )
                tick = _CalibTick(
                    frame=frame,
                    display=display,
                    ok=True,
                    mm_per_px=result.mm_per_px,
                )
            else:
                tick = _CalibTick(frame=frame, display=frame, ok=False, mm_per_px=0.0)

            if self._running:
                self.tick.emit(tick)

            elapsed_ms = (time.perf_counter() - t0) * 1000
            sleep_ms = max(0, self._interval_ms - int(elapsed_ms))
            if sleep_ms > 0:
                self.msleep(sleep_ms)


class CalibrationDialog(QDialog):
    """
    Calibration dialog. Shows live camera feed and detects the 50x50mm white square.
    Right panel: UVC tuning (focus, exposure, contrast, brightness, monochrome).
    """

    def __init__(
        self,
        camera,
        calibration_service,
        camera_index: int,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Калибровка")
        self.setMinimumSize(1000, 560)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)

        self._camera = camera
        self._cal_svc = calibration_service
        self._camera_index = camera_index
        self._mm_per_px: float = 0.0
        self._confirmed = False
        self._settings = load_uvc_settings(camera_index)
        self._camera.update_uvc(self._settings)
        self._syncing_ui = False

        self._build_ui()
        self._sync_ui_from_settings()
        self._start_worker()

        self._apply_timer = QTimer(self)
        self._apply_timer.setSingleShot(True)
        self._apply_timer.setInterval(150)
        self._apply_timer.timeout.connect(self._apply_settings)

        self._res_timer = QTimer(self)
        self._res_timer.timeout.connect(self._update_resolution_label)
        self._res_timer.start(500)
        self._update_resolution_label()

    def _build_ui(self):
        root = QVBoxLayout(self)

        hint = QLabel(
            "Сначала настройте изображение справа, затем положите белый квадрат 50×50 мм в кадр.\n"
            "Кнопка «Подтвердить» активна, когда квадрат найден."
        )
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(hint)

        body = QHBoxLayout()

        # --- Video ---
        video_col = QVBoxLayout()
        self._video = QLabel()
        self._video.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._video.setMinimumSize(640, 360)
        self._video.setStyleSheet(
            "border: 1px solid #C8C0B8; border-radius: 5px; background: #1A1A1A;"
        )
        video_col.addWidget(self._video, 1)

        self._status = QLabel("Ищу квадрат...")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setStyleSheet("font-size: 14px; font-weight: 600; padding: 6px;")
        video_col.addWidget(self._status)
        body.addLayout(video_col, 1)

        # --- UVC panel ---
        uvc_box = QGroupBox("Настройки камеры")
        uvc_box.setMinimumWidth(280)
        uvc_form = QFormLayout(uvc_box)

        self._chk_auto_focus = QCheckBox("Автофокус")
        self._chk_auto_focus.toggled.connect(self._on_uvc_changed)
        uvc_form.addRow(self._chk_auto_focus)

        self._slider_focus = QSlider(Qt.Orientation.Horizontal)
        self._slider_focus.setRange(0, 255)
        self._slider_focus.valueChanged.connect(self._on_uvc_changed)
        uvc_form.addRow("Фокус:", self._slider_focus)

        self._chk_auto_exp = QCheckBox("Автоэкспозиция")
        self._chk_auto_exp.toggled.connect(self._on_uvc_changed)
        uvc_form.addRow(self._chk_auto_exp)

        self._slider_exp = QSlider(Qt.Orientation.Horizontal)
        self._slider_exp.setRange(1, 13)
        self._slider_exp.valueChanged.connect(self._on_uvc_changed)
        uvc_form.addRow("Выдержка:", self._slider_exp)

        self._slider_contrast = QSlider(Qt.Orientation.Horizontal)
        self._slider_contrast.setRange(0, 255)
        self._slider_contrast.valueChanged.connect(self._on_uvc_changed)
        uvc_form.addRow("Контраст:", self._slider_contrast)

        self._slider_brightness = QSlider(Qt.Orientation.Horizontal)
        self._slider_brightness.setRange(0, 255)
        self._slider_brightness.valueChanged.connect(self._on_uvc_changed)
        uvc_form.addRow("Яркость:", self._slider_brightness)

        self._chk_mono = QCheckBox("Монохром")
        self._chk_mono.toggled.connect(self._on_uvc_changed)
        uvc_form.addRow(self._chk_mono)

        self._lbl_res = QLabel("Разрешение: —")
        self._lbl_res.setStyleSheet("color: #666666; font-size: 11px;")
        uvc_form.addRow(self._lbl_res)

        body.addWidget(uvc_box)
        root.addLayout(body, 1)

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

    def _sync_ui_from_settings(self):
        self._syncing_ui = True
        s = self._settings
        self._chk_auto_focus.setChecked(s.auto_focus)
        self._slider_focus.setValue(s.manual_focus)
        self._slider_focus.setEnabled(not s.auto_focus)
        self._chk_auto_exp.setChecked(s.auto_exposure)
        self._slider_exp.setValue(s.exposure_neg)
        self._slider_exp.setEnabled(not s.auto_exposure)
        self._slider_contrast.setValue(s.contrast)
        self._slider_brightness.setValue(s.brightness)
        self._chk_mono.setChecked(s.monochrome)
        self._syncing_ui = False

    def _settings_from_ui(self) -> CameraUvcSettings:
        return CameraUvcSettings(
            auto_focus=self._chk_auto_focus.isChecked(),
            manual_focus=self._slider_focus.value(),
            auto_exposure=self._chk_auto_exp.isChecked(),
            exposure_neg=self._slider_exp.value(),
            contrast=self._slider_contrast.value(),
            brightness=self._slider_brightness.value(),
            monochrome=self._chk_mono.isChecked(),
        ).clamped()

    def _on_uvc_changed(self, *_args):
        if self._syncing_ui:
            return
        self._slider_focus.setEnabled(not self._chk_auto_focus.isChecked())
        self._slider_exp.setEnabled(not self._chk_auto_exp.isChecked())
        self._settings = self._settings_from_ui()
        self._apply_timer.start()

    def _apply_settings(self):
        self._settings = self._settings_from_ui()
        self._camera.update_uvc(self._settings)

    def _update_resolution_label(self):
        w, h = self._camera.get_actual_size()
        if w > 0 and h > 0:
            s = self._settings
            self._lbl_res.setText(
                f"Разрешение: {w}×{h}  |  выдержка: -{s.exposure_neg}  |  фокус: {s.manual_focus}"
            )
        else:
            self._lbl_res.setText("Разрешение: —")

    def _start_worker(self):
        self._worker = _CalibWorker(self._camera, self._cal_svc, interval_ms=60, parent=self)
        self._worker.tick.connect(self._on_tick)
        self._worker.start()

    def _stop_worker(self):
        if hasattr(self, "_worker") and self._worker.isRunning():
            self._worker.stop()
            self._worker.quit()
            self._worker.wait(1000)

    @pyqtSlot(object)
    def _on_tick(self, tick):
        self._show_frame(tick.display)
        if tick.ok:
            self._mm_per_px = tick.mm_per_px
            self._btn_confirm.setEnabled(True)
            self._status.setText(f"Квадрат найден!  мм/пкс = {tick.mm_per_px:.5f}")
            self._status.setStyleSheet(
                "font-size: 14px; font-weight: 600; padding: 6px; color: #2A8A4A;"
            )
        else:
            self._btn_confirm.setEnabled(False)
            self._status.setText("Квадрат не найден — поместите его в кадр")
            self._status.setStyleSheet(
                "font-size: 14px; font-weight: 600; padding: 6px; color: #AA3333;"
            )

    def _show_frame(self, frame_bgr):
        if self._settings.monochrome:
            gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
            h, w = gray.shape
            img = QImage(gray.data, w, h, w, QImage.Format.Format_Grayscale8).copy()
        else:
            rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            img = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        pix = QPixmap.fromImage(img).scaled(
            self._video.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._video.setPixmap(pix)

    def _confirm(self):
        self._settings = self._settings_from_ui()
        save_uvc_settings(self._camera_index, self._settings)
        self._stop_worker()
        self._confirmed = True
        self.accept()

    def _skip(self):
        self._stop_worker()
        self._confirmed = False
        self.accept()

    def closeEvent(self, event):
        self._res_timer.stop()
        self._stop_worker()
        super().closeEvent(event)

    @property
    def mm_per_px(self) -> float:
        """Returns 0.0 if the user skipped calibration."""
        return self._mm_per_px if self._confirmed else 0.0
