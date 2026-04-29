from __future__ import annotations

import sys
import os
from dataclasses import dataclass
from typing import Optional

import numpy as np

# Добавляем src/ в путь, чтобы импортировать модуль без изменения его кода
_SRC_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "src")
if _SRC_PATH not in sys.path:
    sys.path.insert(0, os.path.abspath(_SRC_PATH))

from measure import find_reference_square  # noqa: E402  (из src/measure.py, не трогаем)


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
    Тонкая обёртка над src/measure.find_reference_square().
    Алгоритм поиска квадрата не трогаем — только адаптируем результат.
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
