from __future__ import annotations

from typing import List
import numpy as np
from ultralytics import YOLO

from ...core.interfaces.detector import IDetector
from ...core.domain.models import Detection


class UltralyticsOBBDetector(IDetector):
    """
    Адаптер YOLO OBB.
    Ожидаем классы как строки: "Bolt", "Nut", "Washer".
    """

    def __init__(self, model_path: str, conf_threshold: float = 0.25):
        self._model = YOLO(model_path)
        self._conf = conf_threshold

    def detect(self, image_bgr: np.ndarray, image_path: str = "") -> List[Detection]:
        # Ultralytics принимает numpy image; используем verbose=False.
        results = self._model(image_bgr, verbose=False)

        detections: List[Detection] = []
        for result in results:
            if result.obb is None:
                continue
            obb_data = result.obb.xyxyxyxy.cpu().numpy()          # (N, 8) -> 4 точки
            class_ids = result.obb.cls.cpu().numpy().astype(int)  # (N,)
            confs = None
            try:
                confs = result.obb.conf.cpu().numpy()
            except Exception:
                confs = None

            for i, (box, class_id) in enumerate(zip(obb_data, class_ids)):
                class_name = result.names[class_id]
                if class_name not in ("Bolt", "Nut", "Washer"):
                    continue

                conf = float(confs[i]) if confs is not None else 1.0
                if conf < self._conf:
                    continue

                points = box.reshape(-1, 2).astype(int).tolist()
                detections.append(Detection.new(class_name=class_name, points=points, confidence=conf))

        return detections
