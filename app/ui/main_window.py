from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMainWindow, QStatusBar, QSplitter, QWidget, QVBoxLayout

from ..core.domain.models import SessionState
from ..services_container import ServiceContainer
from .panels.camera_panel import CameraPanel
from .panels.template_panel import TemplatePanel
from .panels.results_panel import ResultsPanel


class MainWindow(QMainWindow):
    """
    Layout: слева видео+управление (CameraPanel), справа счётчики+таблица (ResultsPanel).
    Шаблоны открываются отдельным окном через меню "Категории".
    """

    def __init__(self, state: SessionState, services: ServiceContainer) -> None:
        super().__init__()
        self._state = state
        self._services = services
        self._template_window: QWidget | None = None

        self.setWindowTitle("FastenAI")
        self.resize(1400, 900)

        self._build_menu()
        self._build_central()
        self._build_statusbar()

        self.camera_panel.frame_processed.connect(self.results_panel.update_counts)
        self.template_panel.categories_changed.connect(self._on_categories_changed)
        self.results_panel.manage_templates_requested.connect(self._show_templates)

    def _build_menu(self) -> None:
        mb = self.menuBar()

        file_menu = mb.addMenu("Файл")
        file_menu.addAction("Экспорт CSV").triggered.connect(
            lambda: self.results_panel._export_csv()
        )
        file_menu.addSeparator()
        file_menu.addAction("Выход").triggered.connect(self.close)

        cam_menu = mb.addMenu("Камера")
        cam_menu.addAction("Подключить / Сменить камеру").triggered.connect(
            lambda: self.camera_panel._on_connect()
        )
        cam_menu.addAction("Откалибровать заново").triggered.connect(
            lambda: self.camera_panel._on_calibrate()
        )

        cat_menu = mb.addMenu("Категории")
        cat_menu.addAction("Управление шаблонами...").triggered.connect(
            self._show_templates
        )
        cat_menu.addSeparator()
        cat_menu.addAction("Очистить сессию").triggered.connect(
            lambda: self.results_panel._clear_session()
        )

        help_menu = mb.addMenu("Справка")
        help_menu.addAction("О программе").triggered.connect(self._on_about)

    def _build_central(self) -> None:
        self.camera_panel = CameraPanel(self._state, self._services)
        self.results_panel = ResultsPanel(self._state, self._services)
        self.template_panel = TemplatePanel(self._state, self._services)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.camera_panel)
        splitter.addWidget(self.results_panel)
        splitter.setStretchFactor(0, 7)
        splitter.setStretchFactor(1, 3)
        splitter.setSizes([980, 420])

        self.setCentralWidget(splitter)

    def _build_statusbar(self) -> None:
        self._status = QStatusBar(self)
        self.setStatusBar(self._status)
        self._status.showMessage("Готов к работе. Подключите камеру через меню «Камера».")

    def _show_templates(self) -> None:
        if self._template_window is None or not self._template_window.isVisible():
            win = QWidget(self, Qt.WindowType.Window)
            win.setWindowTitle("Управление шаблонами — FastenAI")
            win.resize(900, 600)
            lay = QVBoxLayout(win)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.addWidget(self.template_panel)
            self._template_window = win
        self._template_window.show()
        self._template_window.raise_()
        self._template_window.activateWindow()

    def _on_categories_changed(self) -> None:
        self.results_panel.refresh()
        self._status.showMessage(
            f"Категорий: {len(self._state.categories)}", 3000
        )

    def _on_about(self) -> None:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.about(
            self,
            "О программе",
            "<b>FastenAI</b><br><br>"
            "Система подсчёта крепёжных изделий с использованием YOLOv8 OBB.<br><br>"
            "Классы: Болт, Гайка, Шайба<br>"
            "Режим 1: подсчёт по типу<br>"
            "Режим 2: подсчёт по типоразмеру",
        )

    def closeEvent(self, event) -> None:
        self.camera_panel.shutdown()
        super().closeEvent(event)