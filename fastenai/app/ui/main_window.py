from __future__ import annotations

from PyQt6.QtWidgets import QMainWindow, QTabWidget

from ...app.services_container import ServiceContainer
from ...core.domain.models import SessionState
from .panels.camera_panel import CameraPanel
from .panels.results_panel import ResultsPanel
from .panels.template_panel import TemplatePanel
from .widgets.status_bar import AppStatusBar


class MainWindow(QMainWindow):
    """Главное окно приложения со вкладками камеры, шаблонов и результатов."""

    def __init__(self, session: SessionState, services: ServiceContainer):
        super().__init__()
        self._session = session
        self._services = services
        self.setWindowTitle("FastenAI")
        self.resize(1600, 1000)

        self.tabs = QTabWidget()
        self.camera_panel = CameraPanel(session, services)
        self.template_panel = TemplatePanel(session, services)
        self.results_panel = ResultsPanel(session, services)
        self.tabs.addTab(self.camera_panel, "Камера")
        self.tabs.addTab(self.template_panel, "Шаблоны")
        self.tabs.addTab(self.results_panel, "Результаты")
        self.setCentralWidget(self.tabs)

        self.status = AppStatusBar(self)
        self.setStatusBar(self.status)

        self.camera_panel.frame_processed.connect(self.results_panel.update_counts)
        self.template_panel.categories_updated.connect(self._on_categories_updated)

    def _on_categories_updated(self, categories) -> None:
        self.status.showMessage(f"Категорий обновлено: {len(categories)}", 2500)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.camera_panel.shutdown()
        super().closeEvent(event)
