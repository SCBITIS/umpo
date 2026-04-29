from __future__ import annotations

from datetime import datetime

from PyQt6.QtWidgets import QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from ....app.services_container import ServiceContainer
from ....core.domain.models import FrameResult, SessionState
from ..dialogs.export_dialog import ExportDialog
from ..widgets.category_table import CategoryTable


class ResultsPanel(QWidget):
    """Панель онлайн-счетчиков, итогов и экспорта."""

    def __init__(self, session: SessionState, services: ServiceContainer, parent=None) -> None:
        super().__init__(parent)
        self._session = session
        self._services = services
        self._images_processed = 0
        self._last_live_counts: dict[str, int] = {}
        self._build_ui()
        self._render_table({})

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        cards = QHBoxLayout()
        self.total_detected = QLabel("0\nОбнаружено")
        self.total_committed = QLabel("0\nЗафиксировано")
        self.images_processed = QLabel("0\nОбработано кадров")
        for card in (self.total_detected, self.total_committed, self.images_processed):
            card.setStyleSheet("background:#2d2d2d;border:1px solid #3a3a3a;padding:12px;font-size:18px;")
            cards.addWidget(card)
        root.addLayout(cards)

        self.table = CategoryTable()
        root.addWidget(self.table, 1)

        toolbar = QHBoxLayout()
        self.export_btn = QPushButton("Экспорт CSV")
        self.clear_btn = QPushButton("Очистить сессию")
        self.last_export = QLabel("Последний экспорт: никогда")
        toolbar.addWidget(self.export_btn)
        toolbar.addWidget(self.clear_btn)
        toolbar.addWidget(self.last_export)
        toolbar.addStretch(1)
        root.addLayout(toolbar)

        self.export_btn.clicked.connect(self._export_csv)
        self.clear_btn.clicked.connect(self._clear_session)

    def update_counts(self, frame_result: FrameResult) -> None:
        self._images_processed += 1
        self._last_live_counts = dict(frame_result.live_counts)
        self._render_table(frame_result.live_counts)
        total_live = sum(frame_result.live_counts.values())
        total_committed = sum(c.committed_total for c in self._session.counters.values())
        self.total_detected.setText(f"{total_live}\nОбнаружено")
        self.total_committed.setText(f"{total_committed}\nЗафиксировано")
        self.images_processed.setText(f"{self._images_processed}\nОбработано кадров")

    def _render_table(self, live_counts: dict[str, int]) -> None:
        self.table.render(self._session, live_counts)

    def _export_csv(self) -> None:
        dialog = ExportDialog(self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        path = dialog.target_path()
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as out:
                out.write("Класс,Категория,Онлайн,Зафиксировано\n")
                for category in self._session.categories:
                    counters = self._session.counters.get(category.id)
                    committed = counters.committed_total if counters else 0
                    live = int(self._last_live_counts.get(category.id, 0))
                    out.write(f"{category.class_name},{category.name},{live},{committed}\n")
            self.last_export.setText(f"Последний экспорт: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        except Exception as exc:
            QMessageBox.critical(self, "Экспорт", str(exc))

    def _clear_session(self) -> None:
        self._session.commit_history.clear()
        self._session.commits_by_image.clear()
        for counter in self._session.counters.values():
            counter.committed_total = 0
            counter.live_count = 0
        self._images_processed = 0
        self._last_live_counts = {}
        self._render_table({})
