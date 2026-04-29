from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

from .config.settings import AppSettings
from .core.domain.models import SessionState
from .core.services.detect_service import DetectService
from .core.services.measure_service import MeasureService
from .core.services.categorize_service import CategorizeService
from .core.services.commit_service import CommitService
from .core.services.overlay_service import OverlayService
from .infra.detectors.ultralytics_obb import UltralyticsOBBDetector
from .app.services_container import ServiceContainer
from .app.ui.main_window import MainWindow
from .app.ui.styles.theme import apply_theme


def main():
    app = QApplication(sys.argv)
    apply_theme(app)

    settings = AppSettings()

    # State
    state = SessionState(pixel_ratio_mm_per_px=settings.pixel_ratio_mm_per_px)

    # Infrastructure
    try:
        detector = UltralyticsOBBDetector(model_path=settings.model_path, conf_threshold=settings.conf_threshold)
    except Exception as e:
        QMessageBox.critical(None, "Ошибка загрузки модели", f"Не удалось загрузить модель: {e}\n\nУстановите правильный путь в config/settings.py")
        return 1

    detect_service = DetectService(detector)
    measure_service = MeasureService(pixel_ratio_mm_per_px=state.pixel_ratio_mm_per_px)
    categorize_service = CategorizeService()
    commit_service = CommitService(state)
    overlay_service = OverlayService()
    services = ServiceContainer(
        detect=detect_service,
        measure=measure_service,
        categorize=categorize_service,
        commit=commit_service,
        overlay=overlay_service,
    )

    w = MainWindow(session=state, services=services)
    w.showMaximized()

    return app.exec()

if __name__ == "__main__":
    sys.exit(main())
