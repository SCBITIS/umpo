from __future__ import annotations

import csv
from datetime import datetime
from typing import Dict

from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QMessageBox,
    QPushButton, QVBoxLayout, QWidget,
)

from ...core.domain.models import FrameResult, SessionState
from ...services_container import ServiceContainer
from ..widgets.counts_table import CountsTable


class ResultsPanel(QWidget):
    """
    Панель результатов: сводные карточки + таблица + экспорт.
    Обновляется при каждом обработанном кадре (через signal из CameraPanel).
    """

    manage_templates_requested = pyqtSignal()  # кнопка "Управление шаблонами"

    def __init__(self, state: SessionState, services: ServiceContainer, parent=None) -> None:
        super().__init__(parent)
        self._state = state
        self._services = services
        self._frames_count = 0
        self._last_live: Dict[str, int] = {}
        self._build_ui()
        self._refresh_table({})

    # ------------------------------------------------------------------ #
    #  UI                                                                  #
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # --- Заголовок + кнопка шаблонов ---
        header_row = QHBoxLayout()
        title = QLabel("Результаты")
        title.setStyleSheet("font-size: 15px; font-weight: 700;")
        header_row.addWidget(title, 1)
        self._btn_templates = QPushButton("⚙ Шаблоны")
        self._btn_templates.setToolTip("Управление шаблонами категорий")
        self._btn_templates.setFixedHeight(26)
        self._btn_templates.clicked.connect(self.manage_templates_requested.emit)
        header_row.addWidget(self._btn_templates)
        root.addLayout(header_row)

        # --- Компактные счётчики в одну строку ---
        summary = QHBoxLayout()
        summary.setSpacing(8)
        self._lbl_detected = self._make_mini_card("0", "На кадре", "#4A90D9")
        self._lbl_committed = self._make_mini_card("0", "Зафиксировано", "#2A8A4A")
        summary.addWidget(self._lbl_detected)
        summary.addWidget(self._lbl_committed)
        root.addLayout(summary)

        # --- Таблица ---
        self._table = CountsTable()
        root.addWidget(self._table, 1)

        # --- Кнопки ---
        btn_row = QHBoxLayout()
        self._btn_export = QPushButton("Экспорт CSV")
        self._btn_export.clicked.connect(self._export_csv)
        self._btn_clear = QPushButton("Сброс")
        self._btn_clear.setObjectName("danger")
        self._btn_clear.clicked.connect(self._clear_session)
        self._lbl_export = QLabel("—")
        self._lbl_export.setObjectName("hint")
        btn_row.addWidget(self._btn_export)
        btn_row.addWidget(self._btn_clear)
        btn_row.addStretch()
        btn_row.addWidget(self._lbl_export)
        root.addLayout(btn_row)

    @staticmethod
    def _make_mini_card(value: str, label: str, color: str) -> QLabel:
        w = QLabel(
            f"<div style='font-size:22px;font-weight:700;color:{color};'>{value}</div>"
            f"<div style='font-size:11px;color:#888;'>{label}</div>"
        )
        w.setObjectName("card")
        w.setTextFormat(Qt.TextFormat.RichText)
        w.setAlignment(Qt.AlignmentFlag.AlignCenter)
        w.setMinimumWidth(80)
        return w

    # оставляем для совместимости со старым кодом
    @staticmethod
    def _make_card(value: str, label: str) -> QLabel:
        return ResultsPanel._make_mini_card(value, label, "#1A1A1A")

    def _set_card(self, lbl: QLabel, value: str, label: str) -> None:
        # Сохраняем цвет из текущего текста (первый style в теге)
        cur = lbl.text()
        import re
        m = re.search(r"color:([^;']+)", cur)
        color = m.group(1).strip() if m else "#1A1A1A"
        lbl.setText(
            f"<div style='font-size:22px;font-weight:700;color:{color};'>{value}</div>"
            f"<div style='font-size:11px;color:#888;'>{label}</div>"
        )

    # ------------------------------------------------------------------ #
    #  Обновление (вызывается из CameraPanel.frame_processed)             #
    # ------------------------------------------------------------------ #

    @pyqtSlot(object)
    def update_counts(self, frame_result: FrameResult) -> None:
        self._frames_count += 1
        self._last_live = dict(frame_result.live_counts)
        self._refresh_table(frame_result.live_counts)

        total_live = sum(frame_result.live_counts.values())
        total_committed = sum(c.committed_total for c in self._state.counters.values())

        self._set_card(self._lbl_detected, str(total_live), "На кадре")
        self._set_card(self._lbl_committed, str(total_committed), "Зафиксировано")

    def refresh(self) -> None:
        """Принудительное обновление таблицы (например после изменения категорий)."""
        self._refresh_table(self._last_live)

    # ------------------------------------------------------------------ #
    #  Экспорт / сброс                                                     #
    # ------------------------------------------------------------------ #

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт результатов", "fasten_results.csv", "CSV (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["Класс", "Категория", "На кадре", "Зафиксировано"])
                for cat in self._state.categories:
                    if not cat.enabled:
                        continue
                    counters = self._state.counters.get(cat.id)
                    committed = counters.committed_total if counters else 0
                    live = int(self._last_live.get(cat.id, 0))
                    from ...core.domain.models import Detection  # noqa
                    cls_ru = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}.get(
                        cat.class_name, cat.class_name
                    )
                    writer.writerow([cls_ru, cat.name, live, committed])

            ts = datetime.now().strftime("%H:%M:%S")
            self._lbl_export.setText(f"Последний экспорт: {ts}")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка экспорта", str(exc))

    def _clear_session(self) -> None:
        reply = QMessageBox.question(
            self, "Очистить сессию",
            "Сбросить все счётчики и историю фиксаций?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._state.commit_history.clear()
        self._state.commits_by_key.clear()
        for c in self._state.counters.values():
            c.committed_total = 0
            c.live_count = 0
        self._frames_count = 0
        self._last_live = {}
        self._refresh_table({})
        self._set_card(self._lbl_detected, "0", "На кадре")
        self._set_card(self._lbl_committed, "0", "Зафиксировано")

    # ------------------------------------------------------------------ #

    def _refresh_table(self, live: Dict[str, int]) -> None:
        self._table.render(self._state, live)
