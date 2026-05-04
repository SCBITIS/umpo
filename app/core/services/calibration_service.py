from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from ...infra.calibration.reference_square import find_reference_square


@dataclass
class CalibrationResult:
    ok: bool
    mm_per_px: float = 0.0
    side_px: float = 0.0
    # 4 угла найденного квадрата в координатах кадра — для отрисовки подсветки
    box: Optional[np.ndarray] = None
    reason: str = ""


class CalibrationService:
    """
    Обёртка над infra/calibration/reference_square.find_reference_square().
    """

    def __init__(self, reference_size_mm: float = 50.0) -> None:
        self._reference_size_mm = reference_size_mm

    def try_calibrate(self, frame_bgr: np.ndarray) -> CalibrationResult:
        """
        Пытается найти калибровочный квадрат в кадре.
        Вызывается на каждом кадре в CalibrationDialog.
        """
        result = find_reference_square(frame_bgr, reference_size_mm=self._reference_size_mm)

        if not result.get("ok", False):
            return CalibrationResult(
                ok=False,
                reason=result.get("reason", "Квадрат не найден"),
            )

        return CalibrationResult(
            ok=True,
            mm_per_px=float(result["mm_per_px"]),
            side_px=float(result.get("side_px", 0.0)),
            box=result.get("box"),  # np.ndarray shape (4,2), float32
        )
