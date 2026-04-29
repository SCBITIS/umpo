from __future__ import annotations

import random
from typing import Dict, Optional, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QColorDialog, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QVBoxLayout, QComboBox,
)

from ...core.domain.models import Category

_CLASS_MAP = {"Болт": "Bolt", "Гайка": "Nut", "Шайба": "Washer"}


def _random_color_bgr() -> Tuple[int, int, int]:
    r = random.randint(60, 230)
    g = random.randint(60, 230)
    b = random.randint(60, 230)
    return (b, g, r)


class AddTemplateDialog(QDialog):
    """
    Диалог добавления шаблона категории.

    Болт   → rule_id='bolt_size',  параметры: длина+ширина+допуски
    Гайка  → rule_id='round_size', параметры: D_out+D_in+допуски
    Шайба  → rule_id='round_size', параметры: D_out+D_in+допуски
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Добавить шаблон")
        self.setMinimumWidth(380)
        self._color_bgr = _random_color_bgr()
        self._result_category: Optional[Category] = None
        self._build_ui()
        self._on_class_changed(self._class_combo.currentText())

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Имя
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("например: Болт М8×40")
        form.addRow("Имя:", self._name_edit)

        # Класс
        self._class_combo = QComboBox()
        self._class_combo.addItems(["Болт", "Гайка", "Шайба"])
        self._class_combo.currentTextChanged.connect(self._on_class_changed)
        form.addRow("Класс:", self._class_combo)

        root.addLayout(form)

        # Цвет
        color_row = QHBoxLayout()
        self._btn_color = QPushButton("Выбрать цвет")
        self._btn_color.clicked.connect(self._pick_color)
        self._btn_rand = QPushButton("Случайный")
        self._btn_rand.clicked.connect(self._rand_color)
        self._color_preview = QLabel("   ")
        self._color_preview.setFixedWidth(32)
        self._update_color_preview()
        color_row.addWidget(self._btn_color)
        color_row.addWidget(self._btn_rand)
        color_row.addWidget(self._color_preview)
        color_row.addStretch()
        root.addLayout(color_row)

        # --- Параметры Болта ---
        self._bolt_widget = self._build_bolt_params()
        root.addWidget(self._bolt_widget)

        # --- Параметры Гайки/Шайбы ---
        self._round_widget = self._build_round_params()
        root.addWidget(self._round_widget)

        self._info = QLabel()
        self._info.setObjectName("hint")
        self._info.setWordWrap(True)
        root.addWidget(self._info)

        # Кнопки
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Добавить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _build_bolt_params(self) -> QGroupBox:
        box = QGroupBox("Параметры болта (мм)")
        form = QFormLayout(box)

        self._bolt_len = self._spin(40.0)
        self._bolt_wid = self._spin(10.0)
        self._bolt_tol_len = self._spin(1.0)
        self._bolt_tol_wid = self._spin(1.0)

        form.addRow("Номинальная длина:", self._bolt_len)
        form.addRow("Номинальная ширина:", self._bolt_wid)
        form.addRow("Допуск длины:", self._bolt_tol_len)
        form.addRow("Допуск ширины:", self._bolt_tol_wid)
        return box

    def _build_round_params(self) -> QGroupBox:
        box = QGroupBox("Параметры гайки/шайбы (мм)")
        form = QFormLayout(box)

        self._round_outer = self._spin(20.0)
        self._round_inner = self._spin(10.0)
        self._round_tol_outer = self._spin(1.0)
        self._round_tol_inner = self._spin(1.0)

        form.addRow("Внешний диаметр:", self._round_outer)
        form.addRow("Внутренний диаметр:", self._round_inner)
        form.addRow("Допуск внешнего:", self._round_tol_outer)
        form.addRow("Допуск внутреннего:", self._round_tol_inner)
        return box

    @staticmethod
    def _spin(default: float) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(0.0, 9999.0)
        s.setDecimals(2)
        s.setValue(default)
        return s

    # ------------------------------------------------------------------ #

    def _on_class_changed(self, cls_ru: str) -> None:
        is_bolt = cls_ru == "Болт"
        self._bolt_widget.setVisible(is_bolt)
        self._round_widget.setVisible(not is_bolt)
        if is_bolt:
            self._info.setText("Болт: правило = длина и ширина OBB ± допуск")
        else:
            self._info.setText("Гайка/Шайба: правило = внешний и внутренний диаметр ± допуск")
        self.adjustSize()

    def _pick_color(self) -> None:
        b, g, r = self._color_bgr
        c = QColorDialog.getColor(QColor(r, g, b), self)
        if c.isValid():
            self._color_bgr = (c.blue(), c.green(), c.red())
            self._update_color_preview()

    def _rand_color(self) -> None:
        self._color_bgr = _random_color_bgr()
        self._update_color_preview()

    def _update_color_preview(self) -> None:
        b, g, r = self._color_bgr
        self._color_preview.setStyleSheet(
            f"background-color: rgb({r},{g},{b}); border: 1px solid #888; border-radius: 3px;"
        )

    def _on_accept(self) -> None:
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Ошибка", "Введите имя шаблона")
            return

        cls_ru = self._class_combo.currentText()
        cls = _CLASS_MAP[cls_ru]

        if cls == "Bolt":
            rule_id = "bolt_size"
            params: Dict[str, float] = {
                "nominal_length_mm": self._bolt_len.value(),
                "nominal_width_mm": self._bolt_wid.value(),
                "tol_length_mm": self._bolt_tol_len.value(),
                "tol_width_mm": self._bolt_tol_wid.value(),
            }
        else:
            rule_id = "round_size"
            params = {
                "nominal_outer_mm": self._round_outer.value(),
                "nominal_inner_mm": self._round_inner.value(),
                "tol_outer_mm": self._round_tol_outer.value(),
                "tol_inner_mm": self._round_tol_inner.value(),
            }

        self._result_category = Category.new(
            name=name,
            class_name=cls,
            color_bgr=self._color_bgr,
            rule_id=rule_id,
            rule_params=params,
        )
        self.accept()

    def get_category(self) -> Optional[Category]:
        """Возвращает созданную Category или None если отменили."""
        self.exec()
        return self._result_category


# Нужен import Qt внутри методов
