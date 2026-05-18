from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import time
from PyQt6.QtCore import Qt, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from ...infra.sources.camera_source import CameraSource


@dataclass(frozen=True)
class CameraConfig:
    device_index: int
    width: int
    height: int
    compute_device: str


# Статичный список разрешений — от QVGA до 4K.
# Проба через cap.set() нестабильна на Windows и блокирует UI,
# поэтому используем фиксированный список + ручной ввод.
_STANDARD_RESOLUTIONS: List[Tuple[int, int]] = [
    (3840, 2160),   # 4K UHD
    (2560, 1440),   # 2K QHD
    (1920, 1080),   # Full HD
    (1280, 720),    # HD
    (1024, 768),    # XGA
    (800, 600),     # SVGA
    (640, 480),     # VGA
    (320, 240),     # QVGA
]

_DEFAULT_RESOLUTION = (1280, 720)


def _resolution_label(w: int, h: int) -> str:
    names = {
        (3840, 2160): "3840 × 2160  (4K UHD)",
        (2560, 1440): "2560 × 1440  (2K QHD)",
        (1920, 1080): "1920 × 1080  (Full HD)",
        (1280, 720):  "1280 × 720   (HD)",
        (1024, 768):  "1024 × 768   (XGA)",
        (800, 600):   "800 × 600    (SVGA)",
        (640, 480):   "640 × 480    (VGA)",
        (320, 240):   "320 × 240    (QVGA)",
    }
    return names.get((w, h), f"{w} × {h}")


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


# ------------------------------------------------------------------ #
#  Фоновый поток: сканирование доступных камер                        #
# ------------------------------------------------------------------ #

class _CameraScanWorker(QThread):
    """Ищет доступные камеры в фоновом потоке (не блокирует UI)."""
    done = pyqtSignal(list)   # list[int] — найденные индексы

    def __init__(self, max_check: int = 8, parent=None) -> None:
        super().__init__(parent)
        self._max_check = max_check

    def run(self) -> None:
        indices = CameraSource.list_available(self._max_check)
        self.done.emit(indices)


# ------------------------------------------------------------------ #
#  Фоновый поток: захват превью-кадра                                  #
# ------------------------------------------------------------------ #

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
            cap = cv2.VideoCapture(int(self._index), cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap = cv2.VideoCapture(int(self._index))
            if not cap.isOpened():
                self.error.emit("Не удалось открыть камеру")
                return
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


# ------------------------------------------------------------------ #
#  Диалог выбора камеры                                               #
# ------------------------------------------------------------------ #

class CameraSelectDialog(QDialog):
    """Выбор камеры + разрешения + устройства расчёта + превью."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Подключение камеры")
        self.setMinimumWidth(520)
        self._preview_worker: Optional[_PreviewWorker] = None
        self._scan_worker: Optional[_CameraScanWorker] = None
        self._build_ui()
        self._scan_cameras()

    # ------------------------------------------------------------------ #
    #  UI
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        # --- Выбор камеры ---
        cam_row = QHBoxLayout()
        self._combo = QComboBox()
        self._combo.setEnabled(False)
        self._lbl_scanning = QLabel("Сканирование...")
        self._lbl_scanning.setStyleSheet("color: #888888;")
        self._btn_refresh = QPushButton("Обновить")
        self._btn_refresh.clicked.connect(self._scan_cameras)
        cam_row.addWidget(QLabel("Камера:"))
        cam_row.addWidget(self._combo, 1)
        cam_row.addWidget(self._lbl_scanning)
        cam_row.addWidget(self._btn_refresh)
        root.addLayout(cam_row)

        # --- Превью ---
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

        # --- Форма: разрешение + устройство ---
        form = QFormLayout()

        res_container = QVBoxLayout()

        # Комбобокс стандартных разрешений
        self._res_combo = QComboBox()
        for w, h in _STANDARD_RESOLUTIONS:
            self._res_combo.addItem(_resolution_label(w, h), (w, h))
        # Выбираем HD (1280x720) по умолчанию
        for i in range(self._res_combo.count()):
            if self._res_combo.itemData(i) == _DEFAULT_RESOLUTION:
                self._res_combo.setCurrentIndex(i)
                break
        self._res_combo.currentIndexChanged.connect(self._on_res_combo_changed)
        res_container.addWidget(self._res_combo)

        # Ряд ручного ввода произвольного разрешения
        custom_row = QHBoxLayout()
        lbl_custom = QLabel("Своё:")
        lbl_custom.setStyleSheet("color: #666666; font-size: 11px;")
        self._edit_w = QLineEdit()
        self._edit_w.setPlaceholderText("Ширина")
        self._edit_w.setFixedWidth(70)
        lbl_x = QLabel("×")
        self._edit_h = QLineEdit()
        self._edit_h.setPlaceholderText("Высота")
        self._edit_h.setFixedWidth(70)
        self._edit_w.textChanged.connect(self._on_custom_res_changed)
        self._edit_h.textChanged.connect(self._on_custom_res_changed)
        custom_row.addWidget(lbl_custom)
        custom_row.addWidget(self._edit_w)
        custom_row.addWidget(lbl_x)
        custom_row.addWidget(self._edit_h)
        custom_row.addStretch()
        res_container.addLayout(custom_row)

        res_widget = QWidget()
        res_widget.setLayout(res_container)
        form.addRow("Разрешение:", res_widget)

        # Устройство расчёта
        self._device_combo = QComboBox()
        for label, dev in _available_compute_devices():
            self._device_combo.addItem(label, dev)
        form.addRow("Устройство расчёта:", self._device_combo)

        root.addLayout(form)

        # --- Кнопки диалога ---
        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._btn_ok = btn_box.button(QDialogButtonBox.StandardButton.Ok)
        self._btn_ok.setText("Подключить")
        self._btn_ok.setEnabled(False)
        btn_box.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        btn_box.accepted.connect(self._on_accept)
        btn_box.rejected.connect(self.reject)
        root.addWidget(btn_box)

    # ------------------------------------------------------------------ #
    #  Сканирование камер (фоновый поток)
    # ------------------------------------------------------------------ #

    def _scan_cameras(self) -> None:
        self._stop_scan_worker()
        self._combo.setEnabled(False)
        self._combo.blockSignals(True)
        self._combo.clear()
        self._combo.blockSignals(False)
        self._btn_ok.setEnabled(False)
        self._btn_refresh.setEnabled(False)
        self._lbl_scanning.setText("Сканирование...")
        self._lbl_scanning.setVisible(True)

        self._scan_worker = _CameraScanWorker(parent=self)
        self._scan_worker.done.connect(self._on_scan_done)
        self._scan_worker.finished.connect(self._scan_worker.deleteLater)
        self._scan_worker.start()

    @pyqtSlot(list)
    def _on_scan_done(self, indices: list) -> None:
        self._scan_worker = None
        self._lbl_scanning.setVisible(False)
        self._btn_refresh.setEnabled(True)

        self._combo.blockSignals(True)
        self._combo.clear()
        if not indices:
            self._combo.addItem("Камеры не найдены", None)
            self._combo.setEnabled(False)
            self._btn_ok.setEnabled(False)
        else:
            for i in indices:
                self._combo.addItem(f"Камера {i}", i)
            self._combo.setEnabled(True)
            self._btn_ok.setEnabled(True)
        self._combo.blockSignals(False)

    def _stop_scan_worker(self) -> None:
        if self._scan_worker is not None:
            self._scan_worker.quit()
            self._scan_worker.wait(1000)
            self._scan_worker = None

    # ------------------------------------------------------------------ #
    #  Разрешение
    # ------------------------------------------------------------------ #

    def _on_res_combo_changed(self) -> None:
        """Сбрасываем поля ручного ввода при выборе из списка."""
        self._edit_w.blockSignals(True)
        self._edit_h.blockSignals(True)
        self._edit_w.clear()
        self._edit_h.clear()
        self._edit_w.blockSignals(False)
        self._edit_h.blockSignals(False)

    def _on_custom_res_changed(self) -> None:
        """При вводе своего разрешения — сбрасываем выбор в комбобоксе."""
        w_text = self._edit_w.text().strip()
        h_text = self._edit_h.text().strip()
        if w_text or h_text:
            self._res_combo.blockSignals(True)
            self._res_combo.setCurrentIndex(-1)
            self._res_combo.blockSignals(False)

    def _get_selected_resolution(self) -> Optional[Tuple[int, int]]:
        """Возвращает (w, h): сначала проверяет ручной ввод, затем комбобокс."""
        w_text = self._edit_w.text().strip()
        h_text = self._edit_h.text().strip()
        if w_text or h_text:
            try:
                w = int(w_text)
                h = int(h_text)
                if w > 0 and h > 0:
                    return (w, h)
            except ValueError:
                pass
            return None  # ввод есть, но некорректный
        return self._res_combo.currentData()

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
        self._stop_all_workers()
        self.accept()

    def _stop_all_workers(self) -> None:
        self._stop_scan_worker()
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
        res = self._get_selected_resolution()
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
