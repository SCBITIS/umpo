from __future__ import annotations

from typing import List
import numpy as np

from ..interfaces.detector import IDetector
from ..domain.models import Detection


class DetectService:
    def __init__(self, detector: IDetector):
        self._detector = detector

    def run(self, image_bgr: np.ndarray, image_path: str) -> List[Detection]:
        return self._detector.detect(image_bgr=image_bgr, image_path=image_path)
