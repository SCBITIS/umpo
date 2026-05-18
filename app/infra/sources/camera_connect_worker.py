from __future__ import annotations

import time

from PyQt6.QtCore import QThread, pyqtSignal

from .camera_settings_store import load as load_uvc_settings
from .camera_source import CameraSource


class CameraConnectWorker(QThread):
    """Connects camera in a background thread so the UI stays responsive."""

    connected = pyqtSignal(object)  # CameraSource
    failed = pyqtSignal(str)

    def __init__(
        self,
        camera_index: int,
        width: int,
        height: int,
        warmup_frames: int = 5,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._index = camera_index
        self._width = width
        self._height = height
        self._warmup = warmup_frames

    def run(self) -> None:
        # Small delay so the CAP_DSHOW driver has time to release the device
        # after the previous capture was stopped in the main thread.
        # This is critical when the user reconnects the same camera index.
        time.sleep(0.3)

        uvc = load_uvc_settings(self._index)
        camera = CameraSource(camera_index=self._index)
        try:
            camera.start(
                width=self._width,
                height=self._height,
                warmup_frames=self._warmup,
                uvc=uvc,
            )
        except ConnectionError as exc:
            self.failed.emit(str(exc))
            return
        self.connected.emit(camera)
