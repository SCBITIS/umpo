from __future__ import annotations

from typing import Dict, Optional, Tuple
import random

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
    QPushButton, QDoubleSpinBox, QColorDialog, QMessageBox
)
from PyQt6.QtGui import QColor


def random_color_bgr() -> Tuple[int, int, int]:
    # не слишком темный
    r = random.randint(60, 255)
    g = random.randint(60, 255)
    b = random.randint(60, 255)
    return (b, g, r)


class AddCategoryDialog(QDialog):
    """
    Для Болт: ввод номиналов + допусков.
    Для Гайка/Шайба: заглушка "все объекты класса" (rule_id=stub_all_class).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Добавить категорию")
        self._color_bgr = random_color_bgr()

        self.name_edit = QLineEdit()
        self.class_combo = QComboBox()
        self.class_combo.addItems(["Болт", "Гайка", "Шайба"])
        self.class_combo.currentTextChanged.connect(self._on_class_changed)

        self.color_btn = QPushButton("Выбрать цвет")
        self.color_btn.clicked.connect(self._pick_color)
        self.rand_color_btn = QPushButton("Случайный цвет")
        self.rand_color_btn.clicked.connect(self._random_color)

        # Bolt fields
        self.len_spin = QDoubleSpinBox()
        self.len_spin.setRange(0, 10000)
        self.len_spin.setDecimals(2)
        self.len_spin.setValue(40.0)

        self.w_spin = QDoubleSpinBox()
        self.w_spin.setRange(0, 10000)
        self.w_spin.setDecimals(2)
        self.w_spin.setValue(10.0)

        self.tol_len_spin = QDoubleSpinBox()
        self.tol_len_spin.setRange(0, 10000)
        self.tol_len_spin.setDecimals(2)
        self.tol_len_spin.setValue(1.0)

        self.tol_w_spin = QDoubleSpinBox()
        self.tol_w_spin.setRange(0, 10000)
        self.tol_w_spin.setDecimals(2)
        self.tol_w_spin.setValue(1.0)

        self.info_label = QLabel("Болт поддерживает правило размера. Гайка/Шайба пока заглушки.")
        self.ok_btn = QPushButton("ОК")
        self.cancel_btn = QPushButton("Отмена")
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)

        lay = QVBoxLayout(self)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Имя:"))
        row1.addWidget(self.name_edit)
        lay.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Класс:"))
        row2.addWidget(self.class_combo)
        lay.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addWidget(self.color_btn)
        row3.addWidget(self.rand_color_btn)
        lay.addLayout(row3)

        lay.addWidget(QLabel("Параметры размера Болт (мм):"))

        grid = QVBoxLayout()
        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Номинальная длина"))
        r1.addWidget(self.len_spin)
        grid.addLayout(r1)

        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Номинальная ширина"))
        r2.addWidget(self.w_spin)
        grid.addLayout(r2)

        r3 = QHBoxLayout()
        r3.addWidget(QLabel("Допуск длины"))
        r3.addWidget(self.tol_len_spin)
        grid.addLayout(r3)

        r4 = QHBoxLayout()
        r4.addWidget(QLabel("Допуск ширины"))
        r4.addWidget(self.tol_w_spin)
        grid.addLayout(r4)

        lay.addLayout(grid)
        lay.addWidget(self.info_label)

        row_btn = QHBoxLayout()
        row_btn.addStretch()
        row_btn.addWidget(self.ok_btn)
        row_btn.addWidget(self.cancel_btn)
        lay.addLayout(row_btn)

        self._on_class_changed(self.class_combo.currentText())

    def _pick_color(self):
        c = QColorDialog.getColor(QColor(self._color_bgr[2], self._color_bgr[1], self._color_bgr[0]), self)
        if c.isValid():
            self._color_bgr = (c.blue(), c.green(), c.red())

    def _random_color(self):
        self._color_bgr = random_color_bgr()

    def _on_class_changed(self, cls: str):
        is_bolt = (cls == "Болт")
        for w in (self.len_spin, self.w_spin, self.tol_len_spin, self.tol_w_spin):
            w.setEnabled(is_bolt)
        if is_bolt:
            self.info_label.setText("Болт: правило = номинал ± допуск.")
        else:
            self.info_label.setText("Гайка/Шайба: заглушка правила = все объекты класса.")

    def get_result(self) -> Optional[Dict]:
        result = self.exec()
        if result != QDialog.DialogCode.Accepted:
            return None

        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Проверка", "Имя обязательно")
            return None

        cls_display = self.class_combo.currentText()
        # Маппинг русских названий на английские для внутреннего использования
        cls_map = {"Болт": "Bolt", "Гайка": "Nut", "Шайба": "Washer"}
        cls = cls_map.get(cls_display, cls_display)

        if cls == "Bolt":
            rule_id = "bolt_size"
            params = {
                "nominal_length_mm": float(self.len_spin.value()),
                "nominal_width_mm": float(self.w_spin.value()),
                "tol_length_mm": float(self.tol_len_spin.value()),
                "tol_width_mm": float(self.tol_w_spin.value()),
            }
        else:
            rule_id = "stub_all_class"
            params = {}

        return {
            "name": name,
            "class_name": cls,
            "color_bgr": self._color_bgr,
            "rule_id": rule_id,
            "rule_params": params
        }
