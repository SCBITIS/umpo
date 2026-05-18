from __future__ import annotations

from dataclasses import dataclass

from .core.services.detect_service import DetectService
from .core.services.measure_service import MeasureService
from .core.services.calibration_service import CalibrationService
from .core.services.categorize_service import CategorizeService
from .core.services.commit_service import CommitService
from .core.services.debug_trace_service import DebugTraceService
from .core.services.overlay_service import OverlayService


@dataclass(frozen=True)
class ServiceContainer:
    detect: DetectService
    measure: MeasureService
    calibration: CalibrationService
    categorize: CategorizeService
    commit: CommitService
    overlay: OverlayService
    debug_trace: DebugTraceService = DebugTraceService()
