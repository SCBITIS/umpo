from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

from .config import AppConfig
from .core.domain.models import SessionState
from .core.services.calibration_service import CalibrationService
from .core.services.categorize_service import CategorizeService
from .core.services.commit_service import CommitService
from .core.services.detect_service import DetectService
from .core.services.measure_service import MeasureService
from .core.services.debug_trace_service import DebugTraceService
from .core.services.overlay_service import OverlayService
from .infra.detectors.ultralytics_obb import UltralyticsOBBDetector
from .services_container import ServiceContainer
from .ui.main_window import MainWindow
from .ui.styles.theme import apply_theme


def main() -> int:
    app = QApplication(sys.argv)
    apply_theme(app)

    config = AppConfig()

    # Загружаем модель
    try:
        detector = UltralyticsOBBDetector(
            model_path=config.model_path,
            conf_threshold=config.conf_threshold,
            imgsz=config.imgsz,
            device=config.compute_device,
        )
    except Exception as exc:
        QMessageBox.critical(
            None,
            "Ошибка загрузки модели",
            f"Не удалось загрузить модель:\n{exc}\n\n"
            f"Путь: {config.model_path}",
        )
        return 1

    # Состояние сессии
    state = SessionState()

    # Сервисы
    services = ServiceContainer(
        detect=DetectService(detector),
        measure=MeasureService(mm_per_px=0.0),
        calibration=CalibrationService(reference_size_mm=config.reference_size_mm),
        categorize=CategorizeService(),
        commit=CommitService(state, snapshots_dir=config.snapshots_dir),
        overlay=OverlayService(),
        debug_trace=DebugTraceService(),
    )

    window = MainWindow(state=state, services=services)
    window.showMaximized()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
