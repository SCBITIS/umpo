from __future__ import annotations

import time
from typing import Optional

import numpy as np
from PyQt6.QtCore import Q_ARG, QMetaObject, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from ...core.domain.models import FrameResult, SessionState
from ...core.services.detect_service import DetectService
from ...services_container import ServiceContainer
from ...infra.sources.camera_source import CameraSource
from ...infra.sources.camera_connect_worker import CameraConnectWorker
from ..dialogs.camera_select import CameraSelectDialog, CameraConfig
from ..dialogs.calibration import CalibrationDialog
from ..widgets.video_label import VideoLabel
from ..worker import FrameThread, FrameWorker, ProcessRequest, ProcessTimings


class CameraPanel(QWidget):
    """
    Центральная панель с видеопотоком.

    Поток запуска:
      1. Нажать «Подключить» -> CameraSelectDialog
      2. Подключение камеры происходит в фоновом потоке (UI не замерзает)
      3. После подключения -> автоматически открывается CalibrationDialog
      4. После калибровки -> запускается видеопоток с детекцией
    """

    frame_processed = pyqtSignal(object)   # FrameResult -- для ResultsPanel
    debug_frame_ready = pyqtSignal(object)  # FrameDebugInfo

    def __init__(self, state: SessionState, services: ServiceContainer, parent=None) -> None:
        super().__init__(parent)
        self._state = state
        self._services = services
        self._camera: Optional[CameraSource] = None
        self._camera_config: Optional[CameraConfig] = None
        self._connect_worker: Optional[CameraConnectWorker] = None

        self._request_seq = 0
        self._pending_id = -1
        self._last_result: Optional[FrameResult] = None
        self._last_frame: Optional[np.ndarray] = None

        self._fps_frames = 0
        self._fps_ts = time.perf_counter()
        self._last_timings: ProcessTimings | None = None

        self._debug_paused = False
        self._debug_step_once = False
        self._last_debug_emit_ts = 0.0
        self._debug_throttle_sec = 1.0

        # Таймер-спиннер для кнопки во время подключения
        self._spinner_timer = QTimer(self)
        self._spinner_timer.timeout.connect(self._spin_btn)
        self._spinner_states = ["Подключение.", "Подключение..", "Подключение..."]
        self._spinner_idx = 0

        self._build_ui()
        self._setup_worker()

        self._capture_timer = QTimer(self)
        self._capture_timer.timeout.connect(self._request_frame)

        self._fps_timer = QTimer(self)
        self._fps_timer.timeout.connect(self._update_fps)

    # ------------------------------------------------------------------ #
    #  UI                                                                  #
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Top bar
        top = QHBoxLayout()
        self._btn_connect = QPushButton("Подключить камеру")
        self._btn_connect.setObjectName("primary")
        self._btn_connect.clicked.connect(self._on_connect)

        self._btn_calibrate = QPushButton("Откалибровать заново")
        self._btn_calibrate.setEnabled(False)
        self._btn_calibrate.clicked.connect(self._on_calibrate)

        self._lbl_cal = QLabel("Не откалибровано")
        self._lbl_cal.setStyleSheet("color: #AA3333; font-weight: 600;")

        self._lbl_fps = QLabel("FPS: --")

        top.addWidget(self._btn_connect)
        top.addWidget(self._btn_calibrate)
        top.addSpacing(16)
        top.addWidget(self._lbl_cal)
        top.addStretch()
        top.addWidget(self._lbl_fps)
        root.addLayout(top)

        # Video
        self._video = VideoLabel()
        root.addWidget(self._video, 1)

        # Bottom bar
        bottom = QHBoxLayout()
        self._btn_fix = QPushButton("Зафиксировать")
        self._btn_fix.setObjectName("primary")
        self._btn_fix.setEnabled(False)
        self._btn_fix.clicked.connect(self._on_fix)

        self._btn_undo = QPushButton("Отменить")
        self._btn_undo.setEnabled(False)
        self._btn_undo.clicked.connect(self._on_undo)

        self._lbl_commits = QLabel("Фиксаций: 0")

        bottom.addWidget(self._btn_fix)
        bottom.addWidget(self._btn_undo)
        bottom.addSpacing(16)
        bottom.addWidget(self._lbl_commits)
        bottom.addStretch()
        root.addLayout(bottom)

    # ------------------------------------------------------------------ #
    #  Worker (детекция)                                                   #
    # ------------------------------------------------------------------ #

    def _setup_worker(self) -> None:
        self._worker = FrameWorker(
            self._services.detect,
            self._services.measure,
            self._services.categorize,
            self._services.debug_trace,
            self._state,
        )
        self._video.detection_clicked.connect(self._on_detection_clicked)
        self._thread = FrameThread()
        self._worker.moveToThread(self._thread)
        self._worker.finished.connect(self._on_processed)
        self._worker.failed.connect(self._on_failed)
        self._thread.start()

    # ------------------------------------------------------------------ #
    #  Подключение камеры                                                  #
    # ------------------------------------------------------------------ #

    def _on_connect(self) -> None:
        dlg = CameraSelectDialog(self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        config = dlg.get_config()
        if config is None:
            return

        self._camera_config = config
        self._start_connect_worker(config)

    def _start_connect_worker(self, config: CameraConfig) -> None:
        """Запускает фоновый поток подключения камеры, блокирует кнопки."""
        if self._connect_worker is not None:
            self._connect_worker.quit()
            self._connect_worker.wait(500)
            self._connect_worker = None

        self._stop_stream()
        if self._camera is not None:
            self._camera.stop()
            self._camera = None

        self._btn_connect.setEnabled(False)
        self._btn_calibrate.setEnabled(False)
        self._spinner_idx = 0
        self._spinner_timer.start(400)

        worker = CameraConnectWorker(
            camera_index=config.device_index,
            width=config.width,
            height=config.height,
        )
        worker.connected.connect(self._on_camera_connected)
        worker.failed.connect(self._on_camera_failed)
        worker.finished.connect(worker.deleteLater)
        self._connect_worker = worker
        worker.start()

    @pyqtSlot(object)
    def _on_camera_connected(self, camera: CameraSource) -> None:
        """Вызывается из главного потока после успешного подключения камеры."""
        self._spinner_timer.stop()
        self._connect_worker = None
        self._camera = camera
        self._btn_connect.setText("Сменить камеру")
        self._btn_connect.setEnabled(True)
        self._btn_calibrate.setEnabled(True)

        if self._camera_config is not None:
            self._apply_compute_device(self._camera_config.compute_device)

        self._run_calibration()

    @pyqtSlot(str)
    def _on_camera_failed(self, error: str) -> None:
        """Вызывается из главного потока при ошибке подключения."""
        self._spinner_timer.stop()
        self._connect_worker = None
        self._btn_connect.setText("Подключить камеру")
        self._btn_connect.setEnabled(True)
        self._btn_calibrate.setEnabled(self._camera is not None)
        QMessageBox.critical(self, "Ошибка камеры", error)

    def _spin_btn(self) -> None:
        """Анимирует текст кнопки пока идёт подключение."""
        self._btn_connect.setText(self._spinner_states[self._spinner_idx % len(self._spinner_states)])
        self._spinner_idx += 1

    def _apply_compute_device(self, device: str) -> None:
        """Переключает детектор на выбранный девайс (CPU / CUDA / MPS)."""
        detector = self._services.detect.detector   # type: ignore[attr-defined]
        if not hasattr(detector, "set_device"):
            return
        try:
            detector.set_device(device)
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Устройство расчёта",
                f"Не удалось переключиться на {device!r}:\n{exc}\n\nИспользуется CPU.",
            )
            try:
                detector.set_device("cpu")
            except Exception:
                pass

    # ------------------------------------------------------------------ #
    #  Калибровка                                                          #
    # ------------------------------------------------------------------ #

    def _on_calibrate(self) -> None:
        if self._camera is None or not self._camera.is_running:
            QMessageBox.warning(self, "Калибровка", "Камера не подключена")
            return
        self._stop_stream()
        self._run_calibration()

    def _run_calibration(self) -> None:
        """Открывает CalibrationDialog, применяет результат и запускает поток."""
        dlg = CalibrationDialog(self._camera, self._services.calibration, self)
        dlg.exec()
        mm_per_px = dlg.mm_per_px

        if mm_per_px > 0:
            self._state.mm_per_px = mm_per_px
            self._services.measure.set_mm_per_px(mm_per_px)
            self._lbl_cal.setText(f"мм/пкс = {mm_per_px:.5f}")
            self._lbl_cal.setStyleSheet("color: #2A8A4A; font-weight: 600;")
        else:
            self._lbl_cal.setText("Без калибровки")
            self._lbl_cal.setStyleSheet("color: #AA7700; font-weight: 600;")

        self._btn_fix.setEnabled(True)
        self._start_stream()

    # ------------------------------------------------------------------ #
    #  Видеопоток                                                          #
    # ------------------------------------------------------------------ #

    def _start_stream(self) -> None:
        self._capture_timer.start(15)
        self._fps_timer.start(1000)

    def _stop_stream(self) -> None:
        self._capture_timer.stop()
        self._fps_timer.stop()
        self._pending_id = -1

    def _request_frame(self) -> None:
        if self._camera is None or not self._camera.is_running:
            return
        if self._pending_id != -1:
            return   # ждём предыдущий результат (anti-queue)

        frame = self._camera.get_frame()
        if frame is None:
            return

        self._request_seq += 1
        rid = self._request_seq
        self._pending_id = rid
        req = ProcessRequest(request_id=rid, frame=frame)  # captured_at фиксируется здесь
        QMetaObject.invokeMethod(
            self._worker,
            "process",
            Qt.ConnectionType.QueuedConnection,
            Q_ARG(object, req),
        )

    @pyqtSlot(int, object, object, object, object)
    def _on_processed(
        self,
        rid: int,
        result: FrameResult,
        frame: np.ndarray,
        timings: ProcessTimings,
        frame_debug: object,
    ) -> None:
        if rid != self._pending_id:
            return
        self._pending_id = -1
        self._last_result = result
        self._last_frame = frame
        self._last_timings = timings

        cat_colors = {c.id: c.color_bgr for c in self._state.categories}
        cat_names  = {c.id: c.name      for c in self._state.categories}
        self._video.set_frame(frame, result.detections, result.matches, cat_colors, cat_names)
        self.frame_processed.emit(result)
        self._maybe_emit_debug(frame_debug)
        self._fps_frames += 1

    def _maybe_emit_debug(self, frame_debug: object) -> None:
        if not self._state.size_debug_enabled or frame_debug is None:
            return
        if self._debug_paused and not self._debug_step_once:
            return
        now = time.perf_counter()
        if not self._debug_paused and (now - self._last_debug_emit_ts) < self._debug_throttle_sec:
            return
        self._debug_step_once = False
        self._last_debug_emit_ts = now
        self.debug_frame_ready.emit(frame_debug)

    def set_debug_paused(self, paused: bool) -> None:
        self._debug_paused = paused

    def request_debug_step(self) -> None:
        if self._debug_paused:
            self._debug_step_once = True

    def _on_detection_clicked(self, detection_id: str) -> None:
        if self._state.size_debug_enabled:
            self.detection_clicked.emit(detection_id)

    detection_clicked = pyqtSignal(str)

    @pyqtSlot(int, str)
    def _on_failed(self, rid: int, error: str) -> None:
        if rid != self._pending_id:
            return
        self._pending_id = -1
        print(f"[FrameWorker] error: {error}")

    def _update_fps(self) -> None:
        elapsed = max(1e-4, time.perf_counter() - self._fps_ts)
        fps = self._fps_frames / elapsed
        self._fps_frames = 0
        self._fps_ts = time.perf_counter()

        if self._last_timings is not None:
            t = self._last_timings
            detail = (
                f"YOLO {t.detect_ms:.0f}ms  "
                f"meas {t.measure_ms:.0f}ms  "
                f"cat {t.categorize_ms:.0f}ms  "
                f"queue {t.queue_ms:.0f}ms"
            )
        else:
            detail = ""
        self._lbl_fps.setText(f"FPS: {fps:.1f}  |  {detail}" if detail else f"FPS: {fps:.1f}")

    # ------------------------------------------------------------------ #
    #  Фиксация                                                            #
    # ------------------------------------------------------------------ #

    def _on_fix(self) -> None:
        if self._last_result is None:
            return
        self._services.commit.commit_all(self._last_result, self._last_frame)
        self._lbl_commits.setText(f"Фиксаций: {len(self._state.commit_history)}")
        self._btn_undo.setEnabled(True)

    def _on_undo(self) -> None:
        rec = self._services.commit.undo_last()
        if rec is None:
            return
        self._lbl_commits.setText(f"Фиксаций: {len(self._state.commit_history)}")
        if not self._state.commit_history:
            self._btn_undo.setEnabled(False)

    # ------------------------------------------------------------------ #
    #  Публичные методы                                                    #
    # ------------------------------------------------------------------ #

    def shutdown(self) -> None:
        self._spinner_timer.stop()
        if self._connect_worker is not None:
            self._connect_worker.quit()
            self._connect_worker.wait(1000)
        self._stop_stream()
        if self._camera:
            self._camera.stop()
        if self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(2000)
