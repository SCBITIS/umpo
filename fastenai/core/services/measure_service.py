from __future__ import annotations

from dataclasses import replace
from typing import List, Tuple
import numpy as np

from ..domain.models import Detection


class MeasureService:
    """
    Сейчас: измерения только по OBB для всех объектов.
    Для Bolt: length_mm/width_mm по двум соседним ребрам (как в вашем примере).
    """

    def __init__(self, pixel_ratio_mm_per_px: float):
        self._pixel_ratio = pixel_ratio_mm_per_px

    def set_pixel_ratio(self, pixel_ratio_mm_per_px: float) -> None:
        self._pixel_ratio = pixel_ratio_mm_per_px

    def enrich(self, detections: List[Detection]) -> List[Detection]:
        out: List[Detection] = []
        for d in detections:
            meas = dict(d.measurements)
            # длины двух ребер (0-1) и (1-2)
            p = np.array(d.points, dtype=np.float32)
            edge1_px = float(np.linalg.norm(p[0] - p[1]))
            edge2_px = float(np.linalg.norm(p[1] - p[2]))
            edge1_mm = edge1_px * self._pixel_ratio
            edge2_mm = edge2_px * self._pixel_ratio
            length = max(edge1_mm, edge2_mm)
            width = min(edge1_mm, edge2_mm)
            meas["edge1_mm"] = edge1_mm
            meas["edge2_mm"] = edge2_mm
            meas["length_mm"] = length
            meas["width_mm"] = width
            out.append(replace(d, measurements=meas))
        return out
