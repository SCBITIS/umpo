from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import QDialog, QFileDialog, QLabel, QPushButton, QVBoxLayout


class ExportDialog(QDialog):
    """Диалог выбора пути для экспорта CSV."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Экспорт результатов")
        self._target_path: str | None = None
        self.path_label = QLabel("Путь не выбран")
        self.pick_btn = QPushButton("Выбрать путь CSV")
        self.pick_btn.clicked.connect(self._pick_path)
        self.ok_btn = QPushButton("Экспорт")
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn = QPushButton("Отмена")
        self.cancel_btn.clicked.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.path_label)
        layout.addWidget(self.pick_btn)
        layout.addWidget(self.ok_btn)
        layout.addWidget(self.cancel_btn)

    def _pick_path(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт CSV", "fastenai_results.csv", "CSV (*.csv)")
        if path:
            self._target_path = path
            self.path_label.setText(str(Path(path)))

    def target_path(self) -> str | None:
        return self._target_path
