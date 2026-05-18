from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import numpy as np


@dataclass(frozen=True)
class RuleCheckResult:
    category_id: str
    category_name: str
    rule_summary: str
    passed: bool
    distance: float
    reasons: Tuple[str, ...]


@dataclass(frozen=True)
class MeasureExtra:
    ok: bool
    note: str
    roi_debug_bgr: Optional[np.ndarray] = None


@dataclass(frozen=True)
class DetectionDebugInfo:
    detection_id: str
    class_name: str
    confidence: float
    measurements: Dict[str, float]
    matched_category_ids: Tuple[str, ...]
    rule_checks: Tuple[RuleCheckResult, ...]
    measure_ok: bool
    measure_note: str
    roi_debug_bgr: Optional[np.ndarray] = None


@dataclass(frozen=True)
class FrameDebugInfo:
    detections: Tuple[DetectionDebugInfo, ...]
    mm_per_px: float
    uncategorized_count: int
