from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
from PyQt6.QtCore import Qt, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)

from ...infra.sources.camera_source import CameraSource


@dataclass(frozen=True)
class CameraConfig:
    device_index: int
    width: int
    height: int
    compute_device: str


_PROBE_RESOLUTIONS: List[Tuple[int, int]] = [
    (3840, 2160), (2560, 1440), (1920, 1080),
    (1280, 720), (1024, 768), (800, 600), (640, 480), (320, 240),
]

_FALLBACK_RESOLUTIONS: List[Tuple[int, int]] = [
    (1920, 1080), (1280, 720), (640, 480),
]


def _available_compute_devices() -> List[Tuple[str, str]]:
    devices = [("CPU", "cpu")]
    try:
        import torch
        if torch.cuda.is_available():
            for i in range(torch.cuda.device_count()):
                name = torch.cuda.get_device_name(i)
                devices.append((f"CUDA - {name}", f"cuda:{i}"))
        if torch.backends.mps.is_available():
            devices.append(("MPS (Apple Silicon)", "mps"))
    except Exception:
        pass
    return devices


class _ResolutionProbeWorker(QThread):
    """Определяет поддерживаемые разрешения в фоновом потоке."""
    done = pyqtSignal(list)

    def __init__(self, index: int, parent=None) -> None:
        super().__init__(parent)
        self._index = index
        self._abort = False

    def abort(self) -> None:
        self._abort = True

    def run(self) -> None:
        try:
            cap = cv2.VideoCapture(int(self._index))
            if not cap.isOpened():
                self.done.emit(_FALLBACK_RESOLUTIONS[:])
                return

            seen: set = set()
            supported: List[Tuple[int, int]] = []
            for w, h in _PROBE_RESOLUTIONS:
                if self._abort:
                    break
                try:
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
                    aw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    ah = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    if (aw, ah) not in seen and aw > 0 and ah > 0:
                        seen.add((aw, ah))
                        supported.append((aw, ah))
                except Exception:
                    continue
            cap.release()

            supported.sort(key=lambda x: x[0] * x[1], reverse=True)
            if not self._abort:
                self.done.emit(supported if supported else _FALLBACK_RESOLUTIONS[:])
        except Exception:
            if not self._abort:
                self.done.emit(_FALLBACK_RESOLUTIONS[:])


class _PreviewWorker(QThread):
    """Захватывает один кадр с камеры в фоновом потоке."""
    frame_ready = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, index: int, parent=None) -> None:
        super().__init__(parent)
        self._index = index

    def run(self) -> None:
        time.sleep(0.3)
        try:
            cap = cv2.VideoCapture(int(self._index))
            if not cap.isOpened():
                self.error.emit("Не удалось открыть камеру")
                return
            # Несколько попыток — первый кадр иногда пустой
            frame = None
            for _ in range(5):
                ok, f = cap.read()
                if ok and f is not None:
                    frame = f
                    break
                time.sleep(0.05)
            cap.release()
            if frame is not None:
                self.frame_ready.emit(frame)
            else:
                self.error.emit("Не удалось получить кадр")
        except Exception as e:
            self.error.emit(f"Ошибка: {e}")


class CameraSelectDialog(QDialog):
    """Выбор камеры + разрешения + устройства расчёта + превью."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Подключение камеры")
        self.setMinimumWidth(500)
        self._preview_worker: Optional[_PreviewWorker] = None
        self._res_worker: Optional[_ResolutionProbeWorker] = None
        self._build_ui()
        self._scan_cameras()

    # ------------------------------------------------------------------ #
    #  UI
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        # Выбор камеры
        cam_row = QHBoxLayout()
        self._combo = QComboBox()
        self._combo.currentIndexChanged.connect(self._on_camera_changed)
        self._btn_refresh = QPushButton("Обновить")
        self._btn_refresh.clicked.connect(self._scan_cameras)
        cam_row.addWidget(QLabel("Камера:"))
        cam_row.addWidget(self._combo, 1)
        cam_row.addWidget(self._btn_refresh)
        root.addLayout(cam_row)

        # Превью
        self._preview = QLabel("Нажмите «Проверить» для просмотра кадра")
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setFixedHeight(200)
        self._preview.setStyleSheet(
            "border: 1px solid #C8C0B8; border-radius: 5px; background: #F0EBE3;"
        )
        root.addWidget(self._preview)

        self._btn_preview = QPushButton("Проверить")
        self._btn_preview.clicked.connect(self._grab_preview)
        root.addWidget(self._btn_preview)

        # Форма: разрешение + устройство
        form = QFormLayout()

        res_row = QHBoxLayout()
        self._res_combo = QComboBox()
        self._res_hint = QLabel("...")
        self._res_hint.setObjectName("hint")
        res_row.addWidget(self._res_combo, 1)
        res_row.addWidget(self._res_hint)
        form.addRow("Разрешение:", res_row)

        self._device_combo = QComboBox()
        for label, dev in _available_compute_devices():
            self._device_combo.addItem(label, dev)
        form.addRow("Устройство расчёта:", self._device_combo)

        root.addLayout(form)

        # Кнопки диалога
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Подключить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._populate_resolutions(_FALLBACK_RESOLUTIONS)

    # ------------------------------------------------------------------ #
    #  Сканирование камер
    # ------------------------------------------------------------------ #

    def _scan_cameras(self) -> None:
        self._combo.blockSignals(True)
        self._combo.clear()
        indices = CameraSource.list_available()
        if not indices:
            self._combo.addItem("Камеры не найдены", None)
        else:
            for i in indices:
                self._combo.addItem(f"Камера {i}", i)
        self._combo.blockSignals(False)
        self._on_camera_changed()

    def _on_camera_changed(self) -> None:
        idx = self._combo.currentData()
        if idx is None:
            return
        self._populate_resolutions(_FALLBACK_RESOLUTIONS)
        self._res_hint.setText("определяю...")
        self._stop_res_worker()
        self._res_worker = _ResolutionProbeWorker(int(idx), self)
        self._res_worker.done.connect(self._on_resolutions_ready)
        self._res_worker.start()

    @pyqtSlot(list)
    def _on_resolutions_ready(self, resolutions: list) -> None:
        self._populate_resolutions(resolutions)
        self._res_hint.setText(f"{len(resolutions)} реж.")

    def _populate_resolutions(self, resolutions: List[Tuple[int, int]]) -> None:
        prev = self._res_combo.currentData()
        self._res_combo.blockSignals(True)
        self._res_combo.clear()
        for w, h in resolutions:
            self._res_combo.addItem(f"{w} x {h}", (w, h))
        if prev is not None:
            for i in range(self._res_combo.count()):
                if self._res_combo.itemData(i) == prev:
                    self._res_combo.setCurrentIndex(i)
                    break
        self._res_combo.blockSignals(False)

    # ------------------------------------------------------------------ #
    #  Превью
    # ------------------------------------------------------------------ #

    def _grab_preview(self) -> None:
        idx = self._combo.currentData()
        if idx is None:
            return
        if self._preview_worker is not None and self._preview_worker.isRunning():
            return
        self._btn_preview.setEnabled(False)
        self._preview.setText("Захватываю кадр...")
        self._preview_worker = _PreviewWorker(int(idx), self)
        self._preview_worker.frame_ready.connect(self._on_preview_frame)
        self._preview_worker.error.connect(self._on_preview_error)
        self._preview_worker.finished.connect(lambda: self._btn_preview.setEnabled(True))
        self._preview_worker.start()

    @pyqtSlot(object)
    def _on_preview_frame(self, frame) -> None:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        img = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        pix = QPixmap.fromImage(img).scaled(
            self._preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._preview.setPixmap(pix)

    @pyqtSlot(str)
    def _on_preview_error(self, msg: str) -> None:
        self._preview.setText(msg)

    # ------------------------------------------------------------------ #
    #  Принять / закрыть
    # ------------------------------------------------------------------ #

    def _on_accept(self) -> None:
        """Останавливаем потоки ДО закрытия диалога."""
        self._stop_all_workers()
        self.accept()

    def _stop_res_worker(self) -> None:
        if self._res_worker is not None:
            self._res_worker.abort()
            self._res_worker.quit()
            self._res_worker.wait(800)
            self._res_worker = None

    def _stop_all_workers(self) -> None:
        self._stop_res_worker()
        if self._preview_worker is not None and self._preview_worker.isRunning():
            self._preview_worker.quit()
            self._preview_worker.wait(800)
            self._preview_worker = None

    def closeEvent(self, event) -> None:
        self._stop_all_workers()
        super().closeEvent(event)

    def reject(self) -> None:
        self._stop_all_workers()
        super().reject()

    # ------------------------------------------------------------------ #
    #  Результат
    # ------------------------------------------------------------------ #

    def get_config(self) -> Optional[CameraConfig]:
        if self.result() != QDialog.DialogCode.Accepted:
            return None
        idx = self._combo.currentData()
        if idx is None:
            return None
        res = self._res_combo.currentData()
        if res is None:
            return None
        w, h = res
        device = self._device_combo.currentData()
        return CameraConfig(
            device_index=int(idx),
            width=w,
            height=h,
            compute_device=device,
        )
