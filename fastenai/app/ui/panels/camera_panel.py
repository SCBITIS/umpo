from __future__ import annotations

import time

from PyQt6.QtCore import Q_ARG, QMetaObject, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ....app.services_container import ServiceContainer
from ....app.worker import FrameProcessorThread, FrameProcessorWorker, ProcessRequest
from ....core.domain.models import FrameResult, SessionState
from ....infra.sources.video_stream import CameraSource
from ..dialogs.camera_select import CameraSelectDialog
from ..widgets.video_label import VideoLabel


class CameraPanel(QWidget):
    """Панель камеры с анти-очередью обработки кадров."""

    frame_processed = pyqtSignal(object)

    def __init__(self, session: SessionState, services: ServiceContainer, parent=None) -> None:
        super().__init__(parent)
        self._session = session
        self._services = services
        self._camera_source: CameraSource | None = None
        self._camera_connected = False
        self._request_seq = 0
        self._pending_request_id = -1
        self._last_frame_result: FrameResult | None = None
        self._frames_in_second = 0
        self._fps_start = time.perf_counter()
        self._current_fps = 0.0
        self._last_resolution = (1920, 1080)

        self._build_ui()
        self._setup_worker()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._request_frame)
        self._fps_timer = QTimer(self)
        self._fps_timer.timeout.connect(self._update_fps)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        top = QHBoxLayout()
        self.source_selector = QComboBox()
        self.source_selector.addItem("USB камера", "usb")
        self.connect_btn = QPushButton("Подключить")
        self.settings_btn = QPushButton("Настройки")
        self.fps_label = QLabel("FPS: 0.0")
        top.addWidget(self.source_selector)
        top.addWidget(self.connect_btn)
        top.addWidget(self.settings_btn)
        top.addWidget(self.fps_label)
        top.addStretch(1)

        self.video_label = VideoLabel()
        bottom = QHBoxLayout()
        self.fix_all_btn = QPushButton("Зафиксировать все")
        self.fix_selected_btn = QPushButton("Зафиксировать выбранное")
        self.undo_btn = QPushButton("Отменить")
        self.commit_counter = QLabel("Фиксаций: 0")
        bottom.addWidget(self.fix_all_btn)
        bottom.addWidget(self.fix_selected_btn)
        bottom.addWidget(self.undo_btn)
        bottom.addWidget(self.commit_counter)
        bottom.addStretch(1)

        root.addLayout(top)
        root.addWidget(self.video_label, 1)
        root.addLayout(bottom)

        self.connect_btn.clicked.connect(self._toggle_connection)
        self.settings_btn.clicked.connect(self._open_settings)
        self.fix_all_btn.clicked.connect(self._fix_all)
        self.fix_selected_btn.clicked.connect(self._fix_selected)
        self.undo_btn.clicked.connect(self._undo)

    def _setup_worker(self) -> None:
        self._worker = FrameProcessorWorker(
            self._services.detect,
            self._services.measure,
            self._services.categorize,
            self._session,
        )
        self._thread = FrameProcessorThread(self._worker)
        self._worker.moveToThread(self._thread)
        self._worker.finished.connect(self._on_processed)
        self._worker.failed.connect(self._on_failed)
        self._thread.start()

    def _toggle_connection(self) -> None:
        if self._camera_connected:
            self._disconnect_camera()
        else:
            self._connect_camera()

    def _connect_camera(self) -> None:
        try:
            cam_idx = 0
            if self._camera_source is not None:
                self._camera_source.stop()
            self._camera_source = CameraSource(camera_index=cam_idx)
            self._camera_source.start()
            self._apply_resolution()
            self._camera_connected = True
            self.connect_btn.setText("Отключить")
            self._timer.start(33)
            self._fps_timer.start(1000)
        except Exception as exc:
            QMessageBox.critical(self, "Камера", f"Не удалось подключиться к камере: {exc}")

    def _disconnect_camera(self) -> None:
        self._timer.stop()
        self._fps_timer.stop()
        self._pending_request_id = -1
        if self._camera_source is not None:
            self._camera_source.stop()
        self._camera_source = None
        self._camera_connected = False
        self.connect_btn.setText("Подключить")
        self.video_label.clear_frame()
        self.fps_label.setText("FPS: 0.0")

    def _apply_resolution(self) -> None:
        if self._camera_source is None or self._camera_source._cap is None:  # noqa: SLF001
            return
        width, height = self._last_resolution
        self._camera_source._cap.set(3, width)  # noqa: SLF001
        self._camera_source._cap.set(4, height)  # noqa: SLF001

    def _open_settings(self) -> None:
        dialog = CameraSelectDialog(self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        config = dialog.get_config()
        if config is not None:
            self._last_resolution = config.resolution
            if self._camera_connected:
                self._apply_resolution()

    def _request_frame(self) -> None:
        if not self._camera_connected or self._camera_source is None:
            return
        if self._pending_request_id != -1:
            return
        frame = self._camera_source.get_frame()
        if frame is None:
            return

        self._request_seq += 1
        rid = self._request_seq
        self._pending_request_id = rid
        req = ProcessRequest(request_id=rid, image_path="camera_frame", image_bgr=frame)
        QMetaObject.invokeMethod(
            self._worker,
            "process",
            Qt.ConnectionType.QueuedConnection,
            Q_ARG(object, req),
        )

    @pyqtSlot(int, object, object)
    def _on_processed(self, request_id: int, frame_result: FrameResult, image_bgr) -> None:
        if request_id != self._pending_request_id:
            return
        self._pending_request_id = -1
        self._last_frame_result = frame_result
        category_names = {c.id: c.name for c in self._session.categories}
        self.video_label.set_frame(image_bgr, frame_result.detections, frame_result.matches, category_names)
        self.frame_processed.emit(frame_result)
        self._frames_in_second += 1

    @pyqtSlot(int, str)
    def _on_failed(self, request_id: int, error: str) -> None:
        if request_id != self._pending_request_id:
            return
        self._pending_request_id = -1
        QMessageBox.warning(self, "Ошибка обработки кадра", error)

    def _update_fps(self) -> None:
        elapsed = max(0.0001, time.perf_counter() - self._fps_start)
        self._current_fps = self._frames_in_second / elapsed
        self._frames_in_second = 0
        self._fps_start = time.perf_counter()
        self.fps_label.setText(f"FPS: {self._current_fps:.1f}")

    def _fix_all(self) -> None:
        if self._last_frame_result is None:
            return
        self._services.commit.commit_all(self._last_frame_result)
        self._update_commit_counter()

    def _fix_selected(self) -> None:
        if self._last_frame_result is None:
            return
        if not self._session.categories:
            QMessageBox.information(self, "Зафиксировать выбранное", "Нет доступных категорий.")
            return
        selected_category_id = self._session.categories[0].id
        self._services.commit.commit_selected(self._last_frame_result, selected_category_id)
        self._update_commit_counter()

    def _undo(self) -> None:
        self._services.commit.undo_last()
        self._update_commit_counter()

    def _update_commit_counter(self) -> None:
        self.commit_counter.setText(f"Фиксаций: {len(self._session.commit_history)}")

    def shutdown(self) -> None:
        self._disconnect_camera()
        if self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(2000)
