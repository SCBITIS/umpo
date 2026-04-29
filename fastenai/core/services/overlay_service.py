from __future__ import annotations

from typing import Dict, List, Tuple
import cv2
import numpy as np

from ..domain.models import Category, Detection, FrameResult


class OverlayService:
    """
    Рисует OBB:
    - если matches пустой -> красный
    - если 1 категория -> ее цвет
    - если 2+ категории (tie) -> фиолетовый (и подпись "MULTI") + можно оставить цветом первой
      (в UI счетчики все равно пойдут в обе категории).
    """

    RED = (0, 0, 255)
    PURPLE = (255, 0, 255)

    def render(self, image_bgr: np.ndarray, frame: FrameResult, categories: List[Category]) -> np.ndarray:
        cat_color = {c.id: c.color_bgr for c in categories}
        cat_name = {c.id: c.name for c in categories}

        out = image_bgr.copy()

        # Маппинг английских названий классов на русские для отображения
        class_name_display_map = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}
        
        for det in frame.detections:
            pts = np.array(det.points, dtype=np.int32).reshape((-1, 1, 2))
            matched = frame.matches.get(det.id, tuple())

            class_name_display = class_name_display_map.get(det.class_name, det.class_name)

            if not matched:
                color = self.RED
                label = class_name_display
            elif len(matched) == 1:
                cid = matched[0]
                color = cat_color.get(cid, self.RED)
                label = f"{class_name_display}:{cat_name.get(cid, cid)}"
            else:
                # tie -> обе
                color = self.PURPLE
                label = f"{class_name_display}:MULTI"

            cv2.polylines(out, [pts], isClosed=True, color=color, thickness=2)

            # подпись
            p0 = tuple(det.points[0])
            L = det.measurements.get("length_mm")
            W = det.measurements.get("width_mm")
            if L is not None and W is not None:
                text = f"{label} L={L:.1f} W={W:.1f}"
            else:
                text = label

            cv2.putText(out, text, p0, cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2, cv2.LINE_AA)

        return out
