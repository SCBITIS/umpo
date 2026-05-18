from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Optional, Tuple

import numpy as np

from ...infra.calibration.reference_square import (
    measure_washer_from_detection,
    measure_round_object_from_detection,
    convert_round_to_mm,
)

from ..domain.debug_info import MeasureExtra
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

    def enrich(
        self,
        detections: List[Detection],
        frame_bgr: np.ndarray,
        *,
        collect_debug: bool = False,
    ) -> Tuple[List[Detection], Optional[Dict[str, MeasureExtra]]]:
        """
        frame_bgr нужен для гайки/шайбы — src/measure вырезает ROI по OBB.
        При collect_debug возвращает MeasureExtra по det.id (ROI для Nut/Washer).
        """
        result: List[Detection] = []
        extras: Optional[Dict[str, MeasureExtra]] = {} if collect_debug else None

        for det in detections:
            if det.class_name == "Bolt":
                enriched, extra = self._measure_bolt(det, collect_debug)
            elif det.class_name in ("Nut", "Washer"):
                enriched, extra = self._measure_round(det, frame_bgr, collect_debug)
            else:
                enriched = det
                extra = None

            result.append(enriched)
            if collect_debug and extras is not None:
                extras[det.id] = extra or MeasureExtra(ok=True, note="")

        return result, extras

    def _measure_bolt(
        self, det: Detection, collect_debug: bool
    ) -> Tuple[Detection, Optional[MeasureExtra]]:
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

        extra: Optional[MeasureExtra] = None
        if collect_debug:
            if self.is_calibrated:
                note = (
                    f"L={meas['length_mm']:.2f} W={meas['width_mm']:.2f} мм "
                    f"(px L={length_px:.1f} W={width_px:.1f})"
                )
            else:
                note = f"px L={length_px:.1f} W={width_px:.1f} — нет калибровки"
            extra = MeasureExtra(ok=True, note=note)

        return replace(det, measurements=meas), extra

    def _measure_round(
        self, det: Detection, frame_bgr: np.ndarray, collect_debug: bool
    ) -> Tuple[Detection, Optional[MeasureExtra]]:
        pts = np.array(det.points, dtype=np.float32)

        if det.class_name == "Washer":
            raw = measure_washer_from_detection(frame_bgr, pts)
        else:
            raw = measure_round_object_from_detection(frame_bgr, pts)

        meas = dict(det.measurements)
        extra: Optional[MeasureExtra] = None

        if not raw.get("ok", False):
            if collect_debug:
                roi = raw.get("debug")
                extra = MeasureExtra(
                    ok=False,
                    note="круги не найдены (outer/inner)",
                    roi_debug_bgr=roi.copy() if roi is not None else None,
                )
            return replace(det, measurements=meas), extra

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
            converted = convert_round_to_mm(raw, self._mm_per_px)
            conv_methods = converted.get("methods", {})
            outer_c = conv_methods.get("outer", {})
            inner_c = conv_methods.get("inner", {})

            if outer_c.get("ok") and "diameter_mm" in outer_c:
                meas["outer_diameter_mm"] = outer_c["diameter_mm"]
                meas["length_mm"] = outer_c["diameter_mm"]

            if inner_c.get("ok") and "diameter_mm" in inner_c:
                meas["inner_diameter_mm"] = inner_c["diameter_mm"]
                meas["width_mm"] = inner_c["diameter_mm"]

        if collect_debug:
            parts = []
            if "outer_diameter_mm" in meas:
                parts.append(f"D_out={meas['outer_diameter_mm']:.2f} мм")
            elif outer_d_px is not None:
                parts.append(f"D_out_px={outer_d_px:.1f}")
            if "inner_diameter_mm" in meas:
                parts.append(f"D_in={meas['inner_diameter_mm']:.2f} мм")
            elif inner_d_px is not None:
                parts.append(f"D_in_px={inner_d_px:.1f}")
            if not self.is_calibrated and parts:
                parts.append("нет калибровки для мм")
            note = ", ".join(parts) if parts else "измерение не удалось"
            roi = raw.get("debug")
            extra = MeasureExtra(
                ok=True,
                note=note,
                roi_debug_bgr=roi.copy() if roi is not None else None,
            )

        return replace(det, measurements=meas), extra
