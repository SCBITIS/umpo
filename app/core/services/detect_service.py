from __future__ import annotations

from typing import List

import numpy as np

from ..domain.models import Detection
from ..interfaces.detector import IDetector


class DetectService:
    def __init__(self, detector: IDetector) -> None:
        self._detector = detector

    def run(self, frame: np.ndarray) -> List[Detection]:
        return self._detector.detect(frame)
