from __future__ import annotations

from typing import Optional, Dict
from ..compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    Qt, pyqtSignal, ItemDataRole, SelectionBehavior, EditTrigger, ResizeMode, StandardButton, FrameHLine, AlignCenter
)

from ..components.glass_card import GlassCard
from ..components.progress_indicator import ProgressWithLabel
from ..themes.theme_manager import ThemeManager
from ....core.domain.models import Category, SessionState


class RightPanel(GlassCard):
    """Правая панель с таблицей категорий и действиями"""
    
    fix_selected_clicked = pyqtSignal()
    fix_all_clicked = pyqtSignal()
    undo_clicked = pyqtSignal()
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent, border_radius=0)
        self._theme_manager = ThemeManager()
        
        self._setup_ui()
        self._apply_theme()
    
    def _setup_ui(self):
        """Создание интерфейса правой панели"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)
        
        # Заголовок
        self._title_label = QLabel("Категории")
        layout.addWidget(self._title_label)
        
        # Разделитель
        separator = QFrame()
        separator.setFrameShape(FrameHLine)
        separator.setFixedHeight(1)
        layout.addWidget(separator)
        
        # Таблица категорий
        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(["Имя", "Класс", "Правило", "Текущее", "Всего", "Цвет"])
        # Используем Interactive режим для ручного изменения размера колонок
        # Stretch для первых колонок (Имя, Правило) чтобы они занимали больше места
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, ResizeMode.Stretch)  # Имя - растягивается
        header.setSectionResizeMode(1, ResizeMode.ResizeToContents)  # Класс - по содержимому
        header.setSectionResizeMode(2, ResizeMode.Stretch)  # Правило - растягивается
        header.setSectionResizeMode(3, ResizeMode.ResizeToContents)  # Текущее - по содержимому
        header.setSectionResizeMode(4, ResizeMode.ResizeToContents)  # Всего - по содержимому
        header.setSectionResizeMode(5, ResizeMode.Interactive)  # Цвет - интерактивный
        self._table.setSelectionBehavior(SelectionBehavior.SelectRows)
        self._table.setEditTriggers(EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)  # Включаем альтернативные цвета для лучшей читаемости
        self._table.setWordWrap(False)  # Не переносим текст в ячейках
        layout.addWidget(self._table, stretch=1)
        
        # Информационная метка
        self._info_label = QLabel("Перетащите изображения/папку или используйте Открыть.")
        self._info_label.setWordWrap(True)
        layout.addWidget(self._info_label)
        
        # Кнопки действий
        actions_layout = QVBoxLayout()
        actions_layout.setSpacing(6)
        
        self._btn_fix_selected = QPushButton("Закрепить выбранное")
        self._btn_fix_all = QPushButton("Закрепить всё")
        self._btn_undo = QPushButton("Отменить")
        
        self._btn_fix_selected.clicked.connect(self.fix_selected_clicked.emit)
        self._btn_fix_all.clicked.connect(self.fix_all_clicked.emit)
        self._btn_undo.clicked.connect(self.undo_clicked.emit)
        
        actions_layout.addWidget(self._btn_fix_selected)
        actions_layout.addWidget(self._btn_fix_all)
        actions_layout.addWidget(self._btn_undo)
        
        layout.addLayout(actions_layout)
        
        # Метка некатегоризированных
        self._uncat_label = QLabel("Без категории (красным): 0")
        layout.addWidget(self._uncat_label)
        
        # Прогресс индикатор (скрыт по умолчанию)
        self._progress = ProgressWithLabel()
        self._progress.hide()
        layout.addWidget(self._progress)
    
    def update_categories_table(self, state: SessionState, live_counts: Optional[Dict[str, int]] = None):
        """Обновить таблицу категорий"""
        live_counts = live_counts or {}
        self._table.setRowCount(0)
        
        theme = self._theme_manager.get_theme()
        
        for category in state.categories:
            state.ensure_category(category)
            counters = state.counters[category.id]
            live = int(live_counts.get(category.id, 0))
            total = int(counters.committed_total)
            
            row = self._table.rowCount()
            self._table.insertRow(row)
            
            # Имя
            item_name = QTableWidgetItem(category.name)
            item_name.setData(ItemDataRole.UserRole, category.id)
            self._table.setItem(row, 0, item_name)
            
            # Класс
            class_display = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}.get(
                category.class_name, category.class_name
            )
            self._table.setItem(row, 1, QTableWidgetItem(class_display))
            
            # Правило
            rule_text = self._rule_summary(category)
            self._table.setItem(row, 2, QTableWidgetItem(rule_text))
            
            # Текущее
            item_live = QTableWidgetItem(str(live))
            item_live.setTextAlignment(AlignCenter)
            self._table.setItem(row, 3, item_live)
            
            # Всего
            item_total = QTableWidgetItem(str(total))
            item_total.setTextAlignment(AlignCenter)
            self._table.setItem(row, 4, item_total)
            
            # Цвет
            b, g, r = category.color_bgr
            color_text = f"RGB({r},{g},{b})"
            self._table.setItem(row, 5, QTableWidgetItem(color_text))
        
        self._apply_table_theme()
    
    def _rule_summary(self, cat: Category) -> str:
        """Получить краткое описание правила категории"""
        if cat.rule_id == "bolt_size":
            L = cat.rule_params.get("nominal_length_mm")
            W = cat.rule_params.get("nominal_width_mm")
            tL = cat.rule_params.get("tol_length_mm", 0.5)
            tW = cat.rule_params.get("tol_width_mm", 0.5)
            return f"L={L}±{tL}, W={W}±{tW}"
        if cat.rule_id == "stub_all_class":
            return "Все объекты класса"
        return cat.rule_id
    
    def selected_category_id(self) -> Optional[str]:
        """Получить ID выбранной категории"""
        selected = self._table.selectionModel().selectedRows()
        if not selected:
            return None
        row = selected[0].row()
        item = self._table.item(row, 0)
        if item is None:
            return None
        return item.data(ItemDataRole.UserRole)
    
    def update_info(self, text: str):
        """Обновить информационную метку"""
        self._info_label.setText(text)
    
    def update_uncategorized_count(self, count: int):
        """Обновить счетчик некатегоризированных"""
        self._uncat_label.setText(f"Без категории (красным): {count}")
    
    def show_progress(self, show: bool = True):
        """Показать/скрыть индикатор прогресса"""
        self._progress.setVisible(show)
    
    def set_progress(self, value: float, text: Optional[str] = None):
        """Установить прогресс"""
        self._progress.set_progress(value, text)
        if not self._progress.isVisible():
            self._progress.show()
    
    def _apply_theme(self):
        """Применить тему к панели"""
        theme = self._theme_manager.get_theme()
        
        # Стили для кнопок
        button_style = f"""
            QPushButton {{
                background-color: {theme.accent};
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: {theme.accent_hover};
            }}
            QPushButton:pressed {{
                background-color: {theme.accent};
            }}
        """
        
        for btn in [self._btn_fix_selected, self._btn_fix_all, self._btn_undo]:
            btn.setStyleSheet(button_style)
        
        # Стили для меток (прозрачный фон)
        label_style = f"color: {theme.text_primary}; font-size: 12px; background-color: transparent;"
        title_style = f"color: {theme.text_primary}; font-size: 16px; font-weight: bold; background-color: transparent;"
        
        self._title_label.setStyleSheet(title_style)
        self._info_label.setStyleSheet(label_style)
        self._uncat_label.setStyleSheet(label_style)
        
        # Стили для разделителя
        separator_style = f"""
            QFrame {{
                background-color: {theme.border};
                max-height: 1px;
                min-height: 1px;
            }}
        """
        for sep in self.findChildren(QFrame):
            if sep.frameShape() == FrameHLine:
                sep.setStyleSheet(separator_style)
        
        # Обновляем фон GlassCard
        self._update_background_style()
        
        self._apply_table_theme()
    
    def _apply_table_theme(self):
        """Применить тему к таблице"""
        theme = self._theme_manager.get_theme()
        
        # Заголовки таблицы - легкий серый фон в светлой теме
        header_bg = "rgba(0, 0, 0, 0.05)"
        
        table_style = f"""
            QTableWidget {{
                background-color: {theme.background};
                border: 1px solid {theme.border};
                border-radius: 6px;
                color: {theme.text_primary};
                gridline-color: {theme.border_light};
            }}
            QHeaderView::section {{
                background-color: {header_bg};
                color: {theme.text_primary};
                padding: 8px;
                border: none;
                border-bottom: 2px solid {theme.border};
                border-right: 1px solid {theme.border_light};
                font-weight: bold;
                font-size: 12px;
            }}
            QHeaderView::section:first {{
                border-left: none;
            }}
            QHeaderView::section:last {{
                border-right: none;
            }}
            QTableWidget::item {{
                background-color: {theme.background};
                padding: 6px;
                color: {theme.text_primary};
                border: none;
            }}
            QTableWidget::item:selected {{
                background-color: {theme.accent};
                color: white;
            }}
            QTableWidget::item:alternate {{
                background-color: {theme.surface};
            }}
        """
        self._table.setStyleSheet(table_style)
        # Включаем альтернативные цвета для четных строк
        self._table.setAlternatingRowColors(True)
