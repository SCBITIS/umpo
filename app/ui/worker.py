from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot

from ..core.domain.models import SessionState
from ..core.services.categorize_service import CategorizeService
from ..core.services.detect_service import DetectService
from ..core.services.measure_service import MeasureService


@dataclass
class ProcessRequest:
    request_id: int
    frame: np.ndarray


class FrameWorker(QObject):
    # request_id, FrameResult, frame_bgr, detect_ms
    finished = pyqtSignal(int, object, object, float)
    failed = pyqtSignal(int, str)

    def __init__(self, detect, measure, categorize, state):
        super().__init__()
        self._detect = detect
        self._measure = measure
        self._categorize = categorize
        self._state = state

    @pyqtSlot(object)
    def process(self, req):
        try:
            frame = req.frame
            image_key = f"camera_{int(time.time() * 1000)}"

            t0 = time.perf_counter()
            dets = self._detect.run(frame)
            detect_ms = (time.perf_counter() - t0) * 1000

            dets = self._measure.enrich(dets, frame)
            result = self._categorize.categorize(
                detections=dets,
                categories=self._state.categories,
                image_key=image_key,
            )
            self.finished.emit(req.request_id, result, frame, detect_ms)
        except Exception as exc:
            self.failed.emit(req.request_id, str(exc))


class FrameThread(QThread):
    def run(self):
        self.exec()
