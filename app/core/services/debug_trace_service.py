from __future__ import annotations

from typing import Dict, List, Mapping, Optional, Tuple

from ..domain.debug_info import (
    DetectionDebugInfo,
    FrameDebugInfo,
    MeasureExtra,
    RuleCheckResult,
)
from ..domain.models import Category, Detection
from ..domain.rules import RuleFactory


class DebugTraceService:
    """Собирает отладочную информацию по кадру для режима типоразмеров."""

    def build_frame_debug(
        self,
        detections: List[Detection],
        categories: List[Category],
        matches: Mapping[str, Tuple[str, ...]],
        measure_extras: Optional[Dict[str, MeasureExtra]],
        mm_per_px: float,
        uncategorized_count: int,
    ) -> FrameDebugInfo:
        active = [c for c in categories if c.enabled]
        rules = {
            c.id: RuleFactory.build(c.rule_id, c.class_name, c.rule_params)
            for c in active
        }
        det_infos: list[DetectionDebugInfo] = []
        for det in detections:
            checks: list[RuleCheckResult] = []
            for cat in active:
                if cat.class_name != det.class_name:
                    continue
                rule = rules[cat.id]
                checks.append(
                    rule.explain(
                        det,
                        category_id=cat.id,
                        category_name=cat.name,
                    )
                )

            checks.sort(key=lambda r: (not r.passed, r.distance))

            extra = (measure_extras or {}).get(det.id)
            measure_ok = extra.ok if extra is not None else True
            measure_note = extra.note if extra is not None else ""
            roi = extra.roi_debug_bgr if extra is not None else None

            matched = matches.get(det.id, tuple())

            det_infos.append(
                DetectionDebugInfo(
                    detection_id=det.id,
                    class_name=det.class_name,
                    confidence=det.confidence,
                    measurements=dict(det.measurements),
                    matched_category_ids=tuple(matched),
                    rule_checks=tuple(checks),
                    measure_ok=measure_ok,
                    measure_note=measure_note,
                    roi_debug_bgr=roi,
                )
            )

        return FrameDebugInfo(
            detections=tuple(det_infos),
            mm_per_px=mm_per_px,
            uncategorized_count=uncategorized_count,
        )
