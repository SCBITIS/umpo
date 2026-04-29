from __future__ import annotations

from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem

from ....core.domain.models import SessionState


class CategoryTable(QTableWidget):
    """Таблица онлайн/зафиксированных счетчиков по категориям."""

    HEADERS = ["Класс", "Категория", "Онлайн", "Зафиксировано", "Цвет"]
    CLASS_NAME_RU = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setColumnCount(len(self.HEADERS))
        self.setHorizontalHeaderLabels(self.HEADERS)
        self.setAlternatingRowColors(True)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setStretchLastSection(True)
        self.setSelectionBehavior(self.SelectionBehavior.SelectRows)

    def render(self, state: SessionState, live_counts: dict[str, int] | None = None) -> None:
        live_counts = live_counts or {}
        self.setRowCount(len(state.categories))
        for row, cat in enumerate(state.categories):
            counters = state.counters.get(cat.id)
            live_value = int(live_counts.get(cat.id, 0))
            committed = counters.committed_total if counters else 0

            values = [
                self.CLASS_NAME_RU.get(cat.class_name, cat.class_name),
                cat.name,
                str(live_value),
                str(committed),
                "",
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                self.setItem(row, col, item)

            color_item = self.item(row, 4)
            b, g, r = cat.color_bgr
            color_item.setBackground(QColor(r, g, b))

            if live_value > 0:
                for col in range(4):
                    self.item(row, col).setBackground(QColor(79, 142, 247, 60))
