from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import cv2
import numpy as np
import time

from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot

from ..core.services.detect_service import DetectService
from ..core.services.measure_service import MeasureService
from ..core.services.categorize_service import CategorizeService
from ..core.domain.models import FrameResult, SessionState
from ..core.domain.models import Detection


@dataclass(frozen=True)
class ProcessRequest:
    request_id: int
    image_path: str
    image_bgr: Optional[np.ndarray] = field(default=None)


class FrameProcessorWorker(QObject):
    finished = pyqtSignal(int, object, object)  # request_id, frame_result, image_bgr (original)
    failed = pyqtSignal(int, str)

    def __init__(self, detect_service: DetectService, measure_service: MeasureService, categorize_service: CategorizeService, state: SessionState):
        super().__init__()
        self._detect = detect_service
        self._measure = measure_service
        self._categorize = categorize_service
        self._state = state

    @pyqtSlot(object)
    def process(self, req: ProcessRequest) -> None:
        try:
            # Если передан numpy array (для видеопотока), используем его
            # Иначе читаем из файла
            if req.image_bgr is not None:
                image_bgr = req.image_bgr.copy()  # Копируем чтобы избежать изменений оригинала
            else:
                image_bgr = cv2.imread(req.image_path)
                if image_bgr is None:
                    self.failed.emit(req.request_id, f"Не удалось прочитать изображение: {req.image_path}")
                    return

            # Для видеопотока используем фиктивный image_path с timestamp
            # для категоризации (если image_path пустой или это камера)
            if req.image_bgr is not None and ("camera_frame" in req.image_path or not req.image_path):
                image_path_for_categorize = f"camera_frame_{int(time.time() * 1000)}"
            else:
                image_path_for_categorize = req.image_path

            dets = self._detect.run(image_bgr=image_bgr, image_path=image_path_for_categorize)
            dets = self._measure.enrich(dets)
            frame = self._categorize.categorize(image_path_for_categorize, dets, self._state.categories)

            self.finished.emit(req.request_id, frame, image_bgr)
        except Exception as e:
            self.failed.emit(req.request_id, str(e))


class FrameProcessorThread(QThread):
    """
    Обертка над Worker в отдельном потоке.
    """
    def __init__(self, worker: FrameProcessorWorker):
        super().__init__()
        self.worker = worker

    def run(self):
        # поток живет, пока приложение живо (обработку запускаем через signals/slots)
        self.exec()
