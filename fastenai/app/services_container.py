from __future__ import annotations

from dataclasses import dataclass

from ..core.services.categorize_service import CategorizeService
from ..core.services.commit_service import CommitService
from ..core.services.detect_service import DetectService
from ..core.services.measure_service import MeasureService
from ..core.services.overlay_service import OverlayService


@dataclass(frozen=True)
class ServiceContainer:
    """Dependency container used by UI layer."""

    detect: DetectService
    measure: MeasureService
    categorize: CategorizeService
    commit: CommitService
    overlay: OverlayService
