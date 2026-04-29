from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import cv2
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class CameraConfig:
    source_type: Literal["usb", "rtsp"]
    device_index: int | None
    rtsp_url: str | None
    resolution: tuple[int, int]


class CameraSelectDialog(QDialog):
    """Выбор источника камеры и проверка подключения."""

    RESOLUTIONS = [(1920, 1080), (1280, 720), (640, 480)]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Настройки камеры")
        self.resize(520, 420)

        self.tabs = QTabWidget()
        self._usb_tab = self._build_usb_tab()
        self._rtsp_tab = self._build_rtsp_tab()
        self.tabs.addTab(self._usb_tab, "USB / Встроенная")
        self.tabs.addTab(self._rtsp_tab, "IP-камера (RTSP)")

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        root = QVBoxLayout(self)
        root.addWidget(self.tabs)
        root.addWidget(buttons)
        self._refresh_cameras()

    def _build_usb_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        row = QHBoxLayout()
        self.usb_combo = QComboBox()
        self.refresh_btn = QPushButton("Обновить")
        self.refresh_btn.clicked.connect(self._refresh_cameras)
        row.addWidget(self.usb_combo, 1)
        row.addWidget(self.refresh_btn)
        layout.addLayout(row)

        self.preview_label = QLabel("Нет превью")
        self.preview_label.setMinimumHeight(180)
        self.preview_label.setStyleSheet("border: 1px solid #3a3a3a;")
        layout.addWidget(self.preview_label)

        self.preview_btn = QPushButton("Снять превью")
        self.preview_btn.clicked.connect(self._grab_preview)
        layout.addWidget(self.preview_btn)

        self.resolution_combo = QComboBox()
        for w, h in self.RESOLUTIONS:
            self.resolution_combo.addItem(f"{w}x{h}", (w, h))
        form = QFormLayout()
        form.addRow("Разрешение", self.resolution_combo)
        layout.addLayout(form)
        layout.addStretch(1)
        return tab

    def _build_rtsp_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        self.rtsp_url = QLineEdit()
        self.rtsp_user = QLineEdit()
        self.rtsp_password = QLineEdit()
        self.rtsp_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.test_btn = QPushButton("Проверить подключение")
        self.test_btn.clicked.connect(self._test_rtsp)
        form.addRow("RTSP URL", self.rtsp_url)
        form.addRow("Логин", self.rtsp_user)
        form.addRow("Пароль", self.rtsp_password)
        form.addRow("", self.test_btn)
        return tab

    def _refresh_cameras(self) -> None:
        self.usb_combo.clear()
        for idx in range(5):
            cap = cv2.VideoCapture(idx)
            if cap.isOpened():
                self.usb_combo.addItem(f"Камера {idx}", idx)
            cap.release()
        if self.usb_combo.count() == 0:
            self.usb_combo.addItem("Камеры не найдены", None)

    def _grab_preview(self) -> None:
        index = self.usb_combo.currentData()
        if index is None:
            return
        cap = cv2.VideoCapture(int(index))
        ok, frame = cap.read()
        cap.release()
        if not ok or frame is None:
            self.preview_label.setText("Не удалось получить превью")
            return
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        image = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        pix = QPixmap.fromImage(image).scaled(
            self.preview_label.size(),
            aspectRatioMode=Qt.AspectRatioMode.KeepAspectRatio,
            transformMode=Qt.TransformationMode.SmoothTransformation,
        )
        self.preview_label.setPixmap(pix)

    def _test_rtsp(self) -> None:
        url = self._build_rtsp_url()
        cap = cv2.VideoCapture(url)
        ok, _ = cap.read()
        cap.release()
        if ok:
            QMessageBox.information(self, "RTSP", "Подключение успешно")
        else:
            QMessageBox.warning(self, "RTSP", "Ошибка подключения")

    def _build_rtsp_url(self) -> str:
        url = self.rtsp_url.text().strip()
        user = self.rtsp_user.text().strip()
        password = self.rtsp_password.text().strip()
        if user and password and "@" not in url and url.startswith("rtsp://"):
            return url.replace("rtsp://", f"rtsp://{user}:{password}@", 1)
        return url

    def get_config(self) -> CameraConfig | None:
        if self.result() != QDialog.DialogCode.Accepted:
            return None
        resolution = self.resolution_combo.currentData()
        if self.tabs.currentIndex() == 0:
            return CameraConfig(
                source_type="usb",
                device_index=self.usb_combo.currentData(),
                rtsp_url=None,
                resolution=resolution,
            )
        return CameraConfig(
            source_type="rtsp",
            device_index=None,
            rtsp_url=self._build_rtsp_url() or None,
            resolution=resolution,
        )
