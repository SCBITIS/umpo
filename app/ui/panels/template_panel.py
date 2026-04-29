from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QVBoxLayout, QWidget, QCheckBox,
)

from ...core.domain.models import Category, SessionState
from ...services_container import ServiceContainer
from ..dialogs.add_template import AddTemplateDialog, EditTemplateDialog

_CLASS_RU = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}

# Дефолтные цвета BGR для трёх классов
_DEFAULT_COLORS = {
    "Bolt":   (60, 140, 240),   # синий
    "Nut":    (60, 200, 100),   # зелёный
    "Washer": (60, 200, 220),   # голубой
}


class TemplatePanel(QWidget):
    """
    Панель управления категориями.

    При первом запуске содержит 3 дефолтные категории (Болт/Гайка/Шайба, all_of_class).
    Пользователь может:
      - включать/выключать категории чекбоксом
      - добавлять шаблоны с типоразмером
      - удалять категории (кроме дефолтных нельзя, только выключить)
    """

    categories_changed = pyqtSignal()

    def __init__(self, state: SessionState, services: ServiceContainer, parent=None) -> None:
        super().__init__(parent)
        self._state = state
        self._services = services
        self._build_ui()
        self._ensure_defaults()
        self._refresh()

    # ------------------------------------------------------------------ #
    #  UI                                                                  #
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        # --- Левая колонка: активные категории ---
        left = QVBoxLayout()

        lbl = QLabel("Активные категории")
        lbl.setStyleSheet("font-size: 14px; font-weight: 600;")
        left.addWidget(lbl)

        self._list = QListWidget()
        left.addWidget(self._list, 1)

        btn_row = QHBoxLayout()
        self._btn_add = QPushButton("+ Добавить шаблон")
        self._btn_add.setObjectName("primary")
        self._btn_add.clicked.connect(self._on_add)

        self._btn_edit = QPushButton("Редактировать")
        self._btn_edit.clicked.connect(self._on_edit)

        self._btn_remove = QPushButton("Удалить")
        self._btn_remove.setObjectName("danger")
        self._btn_remove.clicked.connect(self._on_remove)

        btn_row.addWidget(self._btn_add)
        btn_row.addWidget(self._btn_edit)
        btn_row.addWidget(self._btn_remove)
        left.addLayout(btn_row)

        # Подсказка
        hint = QLabel(
            "Дефолтные категории (Болт/Гайка/Шайба) считают все объекты класса.\n"
            "Добавьте шаблон с типоразмером для точной фильтрации."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        left.addWidget(hint)

        root.addLayout(left, 1)

        # --- Правая колонка: заглушка Polinom:MDM ---
        right = QVBoxLayout()

        lbl2 = QLabel("Импорт из Polinom:MDM")
        lbl2.setStyleSheet("font-size: 14px; font-weight: 600;")
        right.addWidget(lbl2)

        mdm_placeholder = QLabel(
            "Интеграция с Polinom:MDM будет доступна в следующей версии.\n\n"
            "Здесь появится дерево шаблонов из корпоративной базы,\n"
            "которые можно будет импортировать одним кликом."
        )
        mdm_placeholder.setObjectName("hint")
        mdm_placeholder.setWordWrap(True)
        mdm_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mdm_placeholder.setStyleSheet(
            "border: 1px dashed #C8C0B8; border-radius: 8px; padding: 24px; color: #AAAAAA;"
        )
        right.addWidget(mdm_placeholder, 1)

        root.addLayout(right, 1)

    # ------------------------------------------------------------------ #
    #  Логика                                                              #
    # ------------------------------------------------------------------ #

    def _ensure_defaults(self) -> None:
        """Добавляет дефолтные категории если их ещё нет."""
        existing_classes = {c.class_name for c in self._state.categories if c.rule_id == "all_of_class"}
        for cls in ("Bolt", "Nut", "Washer"):
            if cls not in existing_classes:
                cat = Category.new(
                    name=_CLASS_RU[cls],
                    class_name=cls,
                    color_bgr=_DEFAULT_COLORS[cls],
                    rule_id="all_of_class",
                    rule_params={},
                    enabled=True,
                )
                self._state.add_category(cat)

    def _refresh(self) -> None:
        self._list.clear()
        for cat in self._state.categories:
            item = QListWidgetItem()
            widget = _CategoryItem(cat)
            widget.enabled_changed.connect(lambda enabled, c=cat: self._on_toggle(c.id, enabled))
            item.setSizeHint(widget.sizeHint())
            self._list.addItem(item)
            self._list.setItemWidget(item, widget)

    def _on_add(self) -> None:
        dlg = AddTemplateDialog(self)
        cat = dlg.get_category()
        if cat is None:
            return
        self._state.add_category(cat)
        self._refresh()
        self.categories_changed.emit()

    def _on_edit(self) -> None:
        row = self._list.currentRow()
        if row < 0:
            QMessageBox.information(self, "Редактирование", "Выберите шаблон для редактирования.")
            return
        cat = self._state.categories[row]
        dlg = EditTemplateDialog(cat, self)
        updated = dlg.get_category()
        if updated is None:
            return
        self._state.categories[row] = updated
        self._refresh()
        self.categories_changed.emit()

    def _on_remove(self) -> None:
        row = self._list.currentRow()
        if row < 0:
            return
        cat = self._state.categories[row]
        if cat.rule_id == "all_of_class":
            QMessageBox.information(
                self, "Удаление",
                "Дефолтные категории нельзя удалить — можно только выключить чекбоксом."
            )
            return
        reply = QMessageBox.question(
            self, "Удаление",
            f"Удалить категорию «{cat.name}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._state.remove_category(cat.id)
        self._refresh()
        self.categories_changed.emit()

    def _on_toggle(self, cat_id: str, enabled: bool) -> None:
        for i, c in enumerate(self._state.categories):
            if c.id == cat_id:
                # Category frozen=True — пересоздаём с новым enabled
                updated = Category(
                    id=c.id, name=c.name, class_name=c.class_name,
                    color_bgr=c.color_bgr, rule_id=c.rule_id,
                    rule_params=c.rule_params, enabled=enabled,
                )
                self._state.categories[i] = updated
                break
        self.categories_changed.emit()


# ------------------------------------------------------------------ #
#  Вспомогательный виджет строки                                       #
# ------------------------------------------------------------------ #

class _CategoryItem(QWidget):
    enabled_changed = pyqtSignal(bool)

    def __init__(self, cat: Category, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(8)

        # Чекбокс — без текста, чтобы не конфликтовать с name_lbl
        cb = QCheckBox()
        cb.setChecked(cat.enabled)
        cb.setFixedSize(20, 20)
        cb.toggled.connect(self.enabled_changed.emit)

        # Цветной квадрат
        color_lbl = QLabel()
        b, g, r = cat.color_bgr
        color_lbl.setFixedSize(16, 16)
        color_lbl.setStyleSheet(
            f"background-color: rgb({r},{g},{b}); border-radius: 3px; border: 1px solid #888;"
        )

        # Текст
        cls_ru = _CLASS_RU.get(cat.class_name, cat.class_name)
        rule_hint = "все" if cat.rule_id == "all_of_class" else "типоразмер"
        name_lbl = QLabel(f"<b>{cat.name}</b>  <span style='color:#888;font-size:11px;'>({cls_ru} · {rule_hint})</span>")
        name_lbl.setTextFormat(Qt.TextFormat.RichText)

        layout.addWidget(cb)
        layout.addWidget(color_lbl)
        layout.addWidget(name_lbl, 1)
