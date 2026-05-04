from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Tuple

import cv2
from PyQt6.QtCore import Qt, QThread, pyqtSignal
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
    compute_device: str   # 'cpu', 'cuda', 'mps'


# Razresheniya dlya proverki podderzhki kameroy
_PROBE_RESOLUTIONS: List[Tuple[int, int]] = [
    (3840, 2160),
    (2560, 1440),
    (1920, 1080),
    (1280, 720),
    (1024, 768),
    (800, 600),
    (640, 480),
    (320, 240),
]

# Fallback-spisok esli avtodetekt ne srabotal
_FALLBACK_RESOLUTIONS: List[Tuple[int, int]] = [
    (1920, 1080),
    (1280, 720),
    (640, 480),
]


def _probe_resolutions(index: int) -> List[Tuple[int, int]]:
    """
    Otkryvaet kameru i pereborat _PROBE_RESOLUTIONS, proveryaya chto
    cv2 realno ustanovil zaproshennoye razresheniye.
    Vozvrashchayet spisok podderzhivayemykh razresheniy (ot bolshego k menshem).
    """
    supported: List[Tuple[int, int]] = []
    cap = cv2.VideoCapture(int(index), cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(int(index))
    if not cap.isOpened():
        return _FALLBACK_RESOLUTIONS[:]

    seen: set = set()
    for w, h in _PROBE_RESOLUTIONS:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        aw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        ah = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if (aw, ah) not in seen and aw > 0 and ah > 0:
            seen.add((aw, ah))
            supported.append((aw, ah))

    cap.release()
    supported.sort(key=lambda x: x[0] * x[1], reverse=True)
    return supported if supported else _FALLBACK_RESOLUTIONS[:]


def _available_compute_devices() -> list:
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


# ---------------------------------------------------------------------------
#  Fonovyy potok: zakhvat odnogo kadra dlya preview
# ---------------------------------------------------------------------------

class _PreviewWorker(QThread):
    frame_ready = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, index: int, parent=None) -> None:
        super().__init__(parent)
        self._index = index

    def run(self) -> None:
        time.sleep(0.15)
        cap = cv2.VideoCapture(int(self._index), cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap = cv2.VideoCapture(int(self._index))
        if not cap.isOpened():
            self.error.emit("Ne udalos otkryt kameru")
            return
        ok, frame = cap.read()
        cap.release()
        if ok and frame is not None:
            self.frame_ready.emit(frame)
        else:
            self.error.emit("Ne udalos poluchit kadr")


# ---------------------------------------------------------------------------
#  Fonovyy potok: skanirovanie razresheniy
# ---------------------------------------------------------------------------

class _ResolutionProbeWorker(QThread):
    done = pyqtSignal(list)

    def __init__(self, index: int, parent=None) -> None:
        super().__init__(parent)
        self._index = index

    def run(self) -> None:
        resolutions = _probe_resolutions(self._index)
        self.done.emit(resolutions)


# ---------------------------------------------------------------------------
#  Dialog vybora kamery
# ---------------------------------------------------------------------------

class CameraSelectDialog(QDialog):

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Подключение камеры")
        self.setMinimumWidth(500)
        self._config = None
        self._preview_worker = None
        self._res_worker = None
        self._build_ui()
        self._scan_cameras()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        cam_row = QHBoxLayout()
        self._combo = QComboBox()
        self._combo.currentIndexChanged.connect(self._on_camera_changed)
        self._btn_refresh = QPushButton("Обновить")
        self._btn_refresh.clicked.connect(self._scan_cameras)
        cam_row.addWidget(QLabel("Камера:"))
        cam_row.addWidget(self._combo, 1)
        cam_row.addWidget(self._btn_refresh)
        root.addLayout(cam_row)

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

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Подключить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._populate_resolutions(_FALLBACK_RESOLUTIONS)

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

        if self._res_worker is not None:
            self._res_worker.quit()
            self._res_worker.wait(300)

        self._res_worker = _ResolutionProbeWorker(int(idx), self)
        self._res_worker.done.connect(self._on_resolutions_ready)
        self._res_worker.finished.connect(self._res_worker.deleteLater)
        self._res_worker.start()

    def _on_resolutions_ready(self, resolutions: list) -> None:
        self._populate_resolutions(resolutions)
        self._res_hint.setText(f"{len(resolutions)} реж.")

    def _populate_resolutions(self, resolutions) -> None:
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
        self._preview_worker.finished.connect(self._preview_worker.deleteLater)
        self._preview_worker.finished.connect(lambda: self._btn_preview.setEnabled(True))
        self._preview_worker.start()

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

    def _on_preview_error(self, msg: str) -> None:
        self._preview.setText(msg)

    def get_config(self):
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

    def closeEvent(self, event) -> None:
        for worker in (self._preview_worker, self._res_worker):
            if worker is not None and worker.isRunning():
                worker.quit()
                worker.wait(500)
        super().closeEvent(event)
