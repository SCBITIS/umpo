from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot

from ..core.domain.debug_info import FrameDebugInfo
from ..core.domain.models import SessionState
from ..core.services.categorize_service import CategorizeService
from ..core.services.debug_trace_service import DebugTraceService
from ..core.services.detect_service import DetectService
from ..core.services.measure_service import MeasureService


@dataclass
class ProcessRequest:
    request_id: int
    frame: np.ndarray
    captured_at: float = field(default_factory=time.perf_counter)


@dataclass
class ProcessTimings:
    queue_ms: float
    detect_ms: float
    measure_ms: float
    categorize_ms: float
    total_ms: float

    def __str__(self) -> str:
        return (
            f"YOLO {self.detect_ms:.0f}ms  "
            f"meas {self.measure_ms:.0f}ms  "
            f"cat {self.categorize_ms:.0f}ms  "
            f"queue {self.queue_ms:.0f}ms"
        )


class FrameWorker(QObject):
    # request_id, FrameResult, frame_bgr, ProcessTimings, FrameDebugInfo | None
    finished = pyqtSignal(int, object, object, object, object)
    failed = pyqtSignal(int, str)

    def __init__(
        self,
        detect: DetectService,
        measure: MeasureService,
        categorize: CategorizeService,
        debug_trace: DebugTraceService,
        state: SessionState,
    ) -> None:
        super().__init__()
        self._detect = detect
        self._measure = measure
        self._categorize = categorize
        self._debug_trace = debug_trace
        self._state = state

    @pyqtSlot(object)
    def process(self, req: ProcessRequest) -> None:
        try:
            frame = req.frame
            image_key = f"camera_{int(time.time() * 1000)}"

            t_start = time.perf_counter()
            queue_ms = (t_start - req.captured_at) * 1000

            t0 = time.perf_counter()
            dets = self._detect.run(frame)
            detect_ms = (time.perf_counter() - t0) * 1000

            debug_on = self._state.size_debug_enabled
            t1 = time.perf_counter()
            dets, measure_extras = self._measure.enrich(
                dets, frame, collect_debug=debug_on
            )
            measure_ms = (time.perf_counter() - t1) * 1000

            t2 = time.perf_counter()
            result = self._categorize.categorize(
                detections=dets,
                categories=self._state.categories,
                image_key=image_key,
            )
            categorize_ms = (time.perf_counter() - t2) * 1000

            frame_debug: Optional[FrameDebugInfo] = None
            if debug_on:
                frame_debug = self._debug_trace.build_frame_debug(
                    detections=dets,
                    categories=self._state.categories,
                    matches=result.matches,
                    measure_extras=measure_extras,
                    mm_per_px=self._state.mm_per_px,
                    uncategorized_count=result.uncategorized_count,
                )

            total_ms = (time.perf_counter() - t_start) * 1000

            timings = ProcessTimings(
                queue_ms=queue_ms,
                detect_ms=detect_ms,
                measure_ms=measure_ms,
                categorize_ms=categorize_ms,
                total_ms=total_ms,
            )
            self.finished.emit(req.request_id, result, frame, timings, frame_debug)
        except Exception as exc:
            self.failed.emit(req.request_id, str(exc))


class FrameThread(QThread):
    def run(self) -> None:
        self.exec()
