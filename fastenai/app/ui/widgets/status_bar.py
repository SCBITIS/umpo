from __future__ import annotations

from PyQt6.QtWidgets import QLabel, QStatusBar


class AppStatusBar(QStatusBar):
    """Компактный статус-бар с отдельными секциями."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.camera_state = QLabel("камера: отключена")
        self.fps = QLabel("fps: 0")
        self.commit_counter = QLabel("фиксаций: 0")
        self.error = QLabel("")
        self.addPermanentWidget(self.camera_state)
        self.addPermanentWidget(self.fps)
        self.addPermanentWidget(self.commit_counter)
        self.addWidget(self.error, 1)

    def set_camera_state(self, value: str) -> None:
        self.camera_state.setText(f"камера: {value}")

    def set_fps(self, value: float) -> None:
        self.fps.setText(f"fps: {value:.1f}")

    def set_commits(self, count: int) -> None:
        self.commit_counter.setText(f"фиксаций: {count}")

    def set_error(self, message: str) -> None:
        self.error.setText(message)
