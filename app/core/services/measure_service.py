from __future__ import annotations

import sys
import os
from dataclasses import replace
from typing import List

import numpy as np

# Добавляем src/ в путь — не меняем сам модуль
_SRC_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "src")
if _SRC_PATH not in sys.path:
    sys.path.insert(0, os.path.abspath(_SRC_PATH))

from measure import (  # noqa: E402  (из src/measure.py)
    measure_washer_from_detection,
    measure_round_object_from_detection,
    convert_round_to_mm,
)

from ..domain.models import Detection


class MeasureService:
    """
    Обогащает Detection измерениями в мм.

    Болт:
        length_mm, width_mm — по двум рёбрам OBB (длиннее / короче).

    Гайка / Шайба:
        outer_diameter_mm, inner_diameter_mm — через src/measure
        (Hough-круги + морфология, алгоритм не трогаем).
        Также заполняем length_mm = outer_diameter_mm, width_mm = inner_diameter_mm
        для единообразия в правилах категоризации.
    """

    def __init__(self, mm_per_px: float = 0.0) -> None:
        self._mm_per_px = mm_per_px

    def set_mm_per_px(self, value: float) -> None:
        self._mm_per_px = value

    @property
    def is_calibrated(self) -> bool:
        return self._mm_per_px > 0.0

    def enrich(self, detections: List[Detection], frame_bgr: np.ndarray) -> List[Detection]:
        """
        frame_bgr нужен для гайки/шайбы — src/measure вырезает ROI по OBB.
        """
        result: List[Detection] = []
        for det in detections:
            if det.class_name == "Bolt":
                enriched = self._measure_bolt(det)
            elif det.class_name in ("Nut", "Washer"):
                enriched = self._measure_round(det, frame_bgr)
            else:
                enriched = det
            result.append(enriched)
        return result

    # ------------------------------------------------------------------ #
    #  Приватные методы                                                    #
    # ------------------------------------------------------------------ #

    def _measure_bolt(self, det: Detection) -> Detection:
        pts = np.array(det.points, dtype=np.float32)
        edge1 = float(np.linalg.norm(pts[1] - pts[0]))
        edge2 = float(np.linalg.norm(pts[2] - pts[1]))
        length_px = max(edge1, edge2)
        width_px = min(edge1, edge2)

        meas = dict(det.measurements)
        meas["length_px"] = length_px
        meas["width_px"] = width_px

        if self.is_calibrated:
            meas["length_mm"] = length_px * self._mm_per_px
            meas["width_mm"] = width_px * self._mm_per_px

        return replace(det, measurements=meas)

    def _measure_round(self, det: Detection, frame_bgr: np.ndarray) -> Detection:
        pts = np.array(det.points, dtype=np.float32)

        # Выбираем правильную функцию из src/measure в зависимости от класса.
        # measure_washer_from_detection ищет два концентрических круга (outer+inner hole).
        # measure_round_object_from_detection — то же самое (алиас в src/measure.py).
        if det.class_name == "Washer":
            raw = measure_washer_from_detection(frame_bgr, pts)
        else:  # Nut
            raw = measure_round_object_from_detection(frame_bgr, pts)

        meas = dict(det.measurements)

        if not raw.get("ok", False):
            return replace(det, measurements=meas)

        methods = raw.get("methods", {})
        outer = methods.get("outer", {})
        inner = methods.get("inner", {})

        outer_d_px = outer.get("diameter_px") if outer.get("ok") else None
        inner_d_px = inner.get("diameter_px") if inner.get("ok") else None

        if outer_d_px is not None:
            meas["outer_diameter_px"] = outer_d_px
        if inner_d_px is not None:
            meas["inner_diameter_px"] = inner_d_px

        if self.is_calibrated:
            # Используем convert_round_to_mm из src/ — не трогаем логику конвертации
            converted = convert_round_to_mm(raw, self._mm_per_px)
            conv_methods = converted.get("methods", {})
            outer_c = conv_methods.get("outer", {})
            inner_c = conv_methods.get("inner", {})

            if outer_c.get("ok") and "diameter_mm" in outer_c:
                meas["outer_diameter_mm"] = outer_c["diameter_mm"]
                # для единообразия с болтом
                meas["length_mm"] = outer_c["diameter_mm"]

            if inner_c.get("ok") and "diameter_mm" in inner_c:
                meas["inner_diameter_mm"] = inner_c["diameter_mm"]
                meas["width_mm"] = inner_c["diameter_mm"]

        return replace(det, measurements=meas)
