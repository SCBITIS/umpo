from __future__ import annotations

from typing import Dict

from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem

from ...core.domain.models import SessionState

_CLASS_RU = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}
_HEADERS = ["Класс", "Категория", "На кадре", "Зафиксировано", "  "]


class CountsTable(QTableWidget):
    """Таблица счётчиков: живые + накопленные."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setColumnCount(len(_HEADERS))
        self.setHorizontalHeaderLabels(_HEADERS)
        self.setAlternatingRowColors(True)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setStretchLastSection(False)
        self.setSelectionBehavior(self.SelectionBehavior.SelectRows)
        self.setEditTriggers(self.EditTrigger.NoEditTriggers)
        self.horizontalHeader().setMinimumSectionSize(60)
        self.setColumnWidth(0, 70)
        self.setColumnWidth(1, 160)
        self.setColumnWidth(2, 80)
        self.setColumnWidth(3, 110)
        self.setColumnWidth(4, 24)

    def render(self, state: SessionState, live_counts: Dict[str, int] | None = None) -> None:
        live_counts = live_counts or {}
        cats = [c for c in state.categories if c.enabled]
        self.setRowCount(len(cats))

        for row, cat in enumerate(cats):
            counters = state.counters.get(cat.id)
            live = int(live_counts.get(cat.id, 0))
            committed = counters.committed_total if counters else 0

            row_data = [
                _CLASS_RU.get(cat.class_name, cat.class_name),
                cat.name,
                str(live),
                str(committed),
                "",
            ]
            for col, text in enumerate(row_data):
                item = QTableWidgetItem(text)
                item.setTextAlignment(0x0084)   # AlignVCenter | AlignHCenter
                self.setItem(row, col, item)

            # Цветная ячейка
            b, g, r = cat.color_bgr
            self.item(row, 4).setBackground(QColor(r, g, b))

            # Подсветка строки если есть живые объекты
            if live > 0:
                hl = QColor(74, 144, 217, 40)
                for col in range(4):
                    item = self.item(row, col)
                    if item:
                        item.setBackground(hl)
