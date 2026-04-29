from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List
import numpy as np

from ..domain.models import Detection


class IDetector(ABC):
    @abstractmethod
    def detect(self, image_bgr: np.ndarray, image_path: str = "") -> List[Detection]:
        raise NotImplementedError
