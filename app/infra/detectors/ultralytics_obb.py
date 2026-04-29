from __future__ import annotations

from typing import List

import numpy as np
from ultralytics import YOLO

from ...core.domain.models import Detection
from ...core.interfaces.detector import IDetector

# Модель знает эти классы — всё остальное игнорируем
_KNOWN_CLASSES = {"Bolt", "Nut", "Washer"}


class UltralyticsOBBDetector(IDetector):
    """
    Адаптер для YOLOv8 OBB.
    Использует src/detector логику (load_model / run_obb_detection) через прямой
    вызов ultralytics — алгоритм детекции не меняем, только адаптируем вывод
    к доменной модели Detection.
    """

    def __init__(
        self,
        model_path: str,
        conf_threshold: float = 0.25,
        imgsz: int = 960,
        device: str = "cpu",
    ) -> None:
        self._model = YOLO(model_path)
        self._conf = conf_threshold
        self._imgsz = imgsz
        self._device = device

    def set_device(self, device: str) -> None:
        """Переключает устройство инференса (cpu / cuda:0 / mps)."""
        self._device = device
        # Перемещаем модель на новый девайс через ultralytics
        self._model.to(device)

    def detect(self, image_bgr: np.ndarray) -> List[Detection]:
        results = self._model.predict(
            source=image_bgr,
            conf=self._conf,
            imgsz=self._imgsz,
            device=self._device,
            verbose=False,
        )

        detections: List[Detection] = []

        for result in results:
            if result.obb is None or result.obb.xyxyxyxy is None:
                continue
            if len(result.obb.xyxyxyxy) == 0:
                continue

            boxes = result.obb.xyxyxyxy.cpu().numpy()        # (N, 4, 2)
            class_ids = result.obb.cls.cpu().numpy().astype(int)
            confs = result.obb.conf.cpu().numpy()

            for box, cls_id, conf in zip(boxes, class_ids, confs):
                class_name = result.names.get(cls_id, str(cls_id))
                if class_name not in _KNOWN_CLASSES:
                    continue
                if float(conf) < self._conf:
                    continue

                # box shape: (4, 2) — четыре угла OBB
                points = box.reshape(4, 2).astype(int).tolist()
                detections.append(
                    Detection.new(
                        class_name=class_name,
                        points=points,
                        confidence=float(conf),
                    )
                )

        return detections
