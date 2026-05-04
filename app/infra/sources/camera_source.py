from __future__ import annotations

from typing import List, Optional

import cv2
import numpy as np


class CameraSource:
    def __init__(self, camera_index: int = 0) -> None:
        self._index = camera_index
        self._cap: Optional[cv2.VideoCapture] = None

    def start(self, width: int = 1280, height: int = 720, warmup_frames: int = 5) -> None:
        if self._cap is not None:
            self.stop()
        # CAP_DSHOW быстрее MSMF на Windows
        self._cap = cv2.VideoCapture(self._index, cv2.CAP_DSHOW)
        if not self._cap.isOpened():
            self._cap = cv2.VideoCapture(self._index)
        if not self._cap.isOpened():
            self._cap = None
            raise ConnectionError(f"Не удалось открыть камеру {self._index}")
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        # Прогрев: читаем и выбрасываем первые кадры, пока камера выравнивает
        # экспозицию и заполняет внутренний буфер драйвера.
        for _ in range(warmup_frames):
            self._cap.read()

    def stop(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    @property
    def is_running(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    def get_frame(self) -> Optional[np.ndarray]:
        if not self.is_running:
            return None
        ok, frame = self._cap.read()
        return frame if ok else None

    @staticmethod
    def list_available(max_check: int = 8) -> List[int]:
        available: List[int] = []
        for i in range(max_check):
            # Не используем CAP_DSHOW при сканировании — даёт WARN на камерах
            # которые его не поддерживают, и замедляет старт
            cap = cv2.VideoCapture(i)
            if cap.isOpened():
                ok, _ = cap.read()
                if ok:
                    available.append(i)
            cap.release()
        return available
