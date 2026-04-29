from __future__ import annotations

from dataclasses import dataclass

import cv2
from PyQt6.QtCore import Qt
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


_RESOLUTIONS = [(1280, 720), (640, 480), (1920, 1080)]


def _available_compute_devices() -> list[tuple[str, str]]:
    """Возвращает список (label, device_string) реально доступных девайсов."""
    devices = [("CPU", "cpu")]
    try:
        import torch
        if torch.cuda.is_available():
            for i in range(torch.cuda.device_count()):
                name = torch.cuda.get_device_name(i)
                devices.append((f"CUDA — {name}", f"cuda:{i}"))
        if torch.backends.mps.is_available():
            devices.append(("MPS (Apple Silicon)", "mps"))
    except Exception:
        pass
    return devices


class CameraSelectDialog(QDialog):
    """Выбор USB-камеры + девайса расчёта + превью перед подключением."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Подключение камеры")
        self.setMinimumWidth(480)
        self._config: CameraConfig | None = None
        self._build_ui()
        self._scan_cameras()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        # --- выбор камеры ---
        cam_row = QHBoxLayout()
        self._combo = QComboBox()
        self._btn_refresh = QPushButton("Обновить")
        self._btn_refresh.clicked.connect(self._scan_cameras)
        cam_row.addWidget(QLabel("Камера:"))
        cam_row.addWidget(self._combo, 1)
        cam_row.addWidget(self._btn_refresh)
        root.addLayout(cam_row)

        # --- превью ---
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

        # --- разрешение + девайс расчёта ---
        form = QFormLayout()

        self._res_combo = QComboBox()
        for w, h in _RESOLUTIONS:
            self._res_combo.addItem(f"{w} × {h}", (w, h))
        form.addRow("Разрешение:", self._res_combo)

        self._device_combo = QComboBox()
        for label, dev in _available_compute_devices():
            self._device_combo.addItem(label, dev)
        form.addRow("Устройство расчёта:", self._device_combo)

        root.addLayout(form)

        # --- кнопки ---
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Подключить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _scan_cameras(self) -> None:
        self._combo.clear()
        indices = CameraSource.list_available()
        if not indices:
            self._combo.addItem("Камеры не найдены", None)
        else:
            for i in indices:
                self._combo.addItem(f"Камера {i}", i)

    def _grab_preview(self) -> None:
        idx = self._combo.currentData()
        if idx is None:
            return
        cap = cv2.VideoCapture(int(idx))
        ok, frame = cap.read()
        cap.release()
        if not ok or frame is None:
            self._preview.setText("Не удалось получить кадр")
            return
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        img = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        pix = QPixmap.fromImage(img).scaled(
            self._preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._preview.setPixmap(pix)

    def get_config(self) -> CameraConfig | None:
        if self.result() != QDialog.DialogCode.Accepted:
            return None
        idx = self._combo.currentData()
        if idx is None:
            return None
        w, h = self._res_combo.currentData()
        device = self._device_combo.currentData()
        return CameraConfig(
            device_index=int(idx),
            width=w,
            height=h,
            compute_device=device,
        )
