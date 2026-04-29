from __future__ import annotations

from typing import Dict, List, Tuple

import cv2
import numpy as np

from ..domain.models import Category, Detection, FrameResult

# Цвета BGR
_RED = (0, 0, 220)
_PURPLE = (220, 60, 220)
_CALIB_COLOR = (0, 220, 220)   # цвет рамки калибровочного квадрата

_CLASS_RU = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}


class OverlayService:
    """
    Рисует OBB детекций поверх кадра.
    - подошла 1 категория  → цвет категории
    - подошло 2+ (tie)     → фиолетовый
    - не подошло ни одной  → красный
    """

    def render(
        self,
        image_bgr: np.ndarray,
        frame: FrameResult,
        categories: List[Category],
    ) -> np.ndarray:
        cat_color: Dict[str, Tuple[int, int, int]] = {c.id: c.color_bgr for c in categories}
        cat_name: Dict[str, str] = {c.id: c.name for c in categories}

        out = image_bgr.copy()

        for det in frame.detections:
            pts = np.array(det.points, dtype=np.int32).reshape((-1, 1, 2))
            matched = frame.matches.get(det.id, tuple())
            cls_ru = _CLASS_RU.get(det.class_name, det.class_name)

            if not matched:
                color = _RED
                label = cls_ru
            elif len(matched) == 1:
                cid = matched[0]
                color = cat_color.get(cid, _RED)
                label = f"{cls_ru}: {cat_name.get(cid, '')}"
            else:
                color = _PURPLE
                labels = "/".join(cat_name.get(cid, cid) for cid in matched)
                label = f"{cls_ru}: {labels}"

            cv2.polylines(out, [pts], isClosed=True, color=color, thickness=2, lineType=cv2.LINE_AA)

            # Измерения в подписи
            meas = det.measurements
            parts = [label]
            if "length_mm" in meas and "width_mm" in meas:
                parts.append(f"L={meas['length_mm']:.1f} W={meas['width_mm']:.1f}")
            elif "outer_diameter_mm" in meas:
                parts.append(f"D_out={meas['outer_diameter_mm']:.1f}")
                if "inner_diameter_mm" in meas:
                    parts[-1] += f" D_in={meas['inner_diameter_mm']:.1f}"

            text = " | ".join(parts)
            p0 = (int(det.points[0][0]), int(det.points[0][1]))
            _draw_label(out, text, p0, color)

        return out

    def draw_calibration_box(
        self, image_bgr: np.ndarray, box: np.ndarray, mm_per_px: float
    ) -> np.ndarray:
        """Рисует жёлтый контур найденного калибровочного квадрата."""
        out = image_bgr.copy()
        pts = np.round(box).astype(np.int32).reshape((-1, 1, 2))
        cv2.polylines(out, [pts], isClosed=True, color=_CALIB_COLOR, thickness=2, lineType=cv2.LINE_AA)
        cv2.putText(
            out,
            f"мм/пкс = {mm_per_px:.4f}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            _CALIB_COLOR,
            2,
            cv2.LINE_AA,
        )
        return out


def _draw_label(img: np.ndarray, text: str, pos: Tuple[int, int], color: Tuple[int, int, int]) -> None:
    (tw, th), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
    x = max(0, pos[0])
    y = max(th + 4, pos[1] - 4)
    cv2.rectangle(img, (x, y - th - 4), (x + tw + 4, y + baseline), color, -1)
    cv2.putText(img, text, (x + 2, y - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (20, 20, 20), 1, cv2.LINE_AA)
