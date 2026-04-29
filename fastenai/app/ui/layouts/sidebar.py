from __future__ import annotations

from typing import Optional, List
from ..compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QListWidget, QListWidgetItem, QFrame, QDoubleSpinBox, Qt, pyqtSignal, QColor, FrameHLine, FrameSunken, QFontMetrics, TextElideMode, ElideRight, QTimer, QSize
)

from ..components.glass_card import GlassCard
from ..themes.theme_manager import ThemeManager
from ....core.domain.models import Category


class CategoryListItem(QWidget):
    """Элемент списка категорий в sidebar"""
    
    def __init__(self, category: Category, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._category = category
        self._theme_manager = ThemeManager()
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(8)
        
        # Цветной индикатор
        self._color_indicator = QLabel()
        self._color_indicator.setFixedSize(12, 12)
        self._color_indicator.setStyleSheet(f"""
            background-color: rgb({category.color_bgr[2]}, {category.color_bgr[1]}, {category.color_bgr[0]});
            border-radius: 6px;
            border: 1px solid rgba(255, 255, 255, 0.2);
        """)
        
        # Название категории (с поддержкой elide)
        self._name_label = QLabel()
        self._name_label.setWordWrap(False)  # Не переносим текст
        self._name_label.setMinimumHeight(20)  # Минимальная высота для текста
        self._full_name = category.name  # Сохраняем полное имя
        
        # Класс (Болт/Гайка/Шайба)
        class_display = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}.get(category.class_name, category.class_name)
        self._class_label = QLabel(f"({class_display})")
        self._class_label.setMinimumHeight(20)  # Минимальная высота для текста
        # Фиксированная ширина не критична - layout сам управляет размерами
        
        layout.addWidget(self._color_indicator)
        layout.addWidget(self._name_label, stretch=1)  # Название растягивается
        layout.addWidget(self._class_label)  # Класс справа
        
        self._apply_theme()
    
    def sizeHint(self):
        """Возвращает рекомендуемый размер виджета"""
        hint = super().sizeHint()
        # Минимальная высота: margins (6+6=12) + высота контента (20) = 32px минимум
        return hint if hint.height() >= 32 else QSize(hint.width(), 32)
    
    def resizeEvent(self, event):
        """Обработка изменения размера - обрезаем текст с многоточием"""
        super().resizeEvent(event)
        self._update_elided_text()
    
    def _update_elided_text(self):
        """Обновить текст с обрезкой (elide) - используем реальную геометрию"""
        if not self._name_label or not self._name_label.isVisible():
            return
        
        # Получаем реальную ширину виджета категории
        widget_width = self.width()
        if widget_width <= 0:
            # Если виджет еще не имеет размера, устанавливаем полное имя
            self._name_label.setText(self._full_name)
            self._name_label.setToolTip(self._full_name)
            return
        
        # Используем реальную геометрию элементов для точного расчета
        layout = self.layout()
        margins = layout.contentsMargins()
        total_margins = margins.left() + margins.right()
        
        # Реальная ширина индикатора (фиксированная 12px)
        indicator_width = 12
        
        # Ширина класса - рассчитываем через QFontMetrics по тексту
        font_metrics_class = QFontMetrics(self._class_label.font())
        class_text = self._class_label.text()
        class_text_width = font_metrics_class.horizontalAdvance(class_text) + 4  # +4 для запаса
        
        # Spacing между элементами (между индикатором и именем, между именем и классом)
        spacing_total = layout.spacing() * 2
        
        # Доступная ширина для названия = общая ширина - все остальное
        available_width = widget_width - indicator_width - class_text_width - total_margins - spacing_total
        
        # Если доступная ширина слишком мала, устанавливаем минимум
        if available_width < 30:
            available_width = max(30, widget_width - 150)  # Минимум 30px или widget_width - 150px
        
        # Используем QFontMetrics для обрезки текста с многоточием
        font_metrics = QFontMetrics(self._name_label.font())
        elided_text = font_metrics.elidedText(
            self._full_name,
            ElideRight,
            max(available_width, 30)  # Минимум 30px
        )
        self._name_label.setText(elided_text)
        
        # Всегда показываем tooltip с полным названием
        self._name_label.setToolTip(self._full_name)
    
    def _apply_theme(self):
        """Применить тему к элементам"""
        theme = self._theme_manager.get_theme()
        self._name_label.setStyleSheet(f"color: {theme.text_primary}; font-size: 13px; background-color: transparent;")
        # Настраиваем выравнивание
        self._name_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        
        self._class_label.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px; background-color: transparent;")
        self._class_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        
        # Обновляем elided текст после применения темы (только если виджет уже имеет размер)
        # При создании виджета размер еще может быть 0, поэтому используем полное имя
        if self.width() > 0:
            self._update_elided_text()
        else:
            # При создании просто устанавливаем полное имя
            self._name_label.setText(self._full_name)
            self._name_label.setToolTip(self._full_name)
    
    @property
    def category(self) -> Category:
        return self._category


class Sidebar(GlassCard):
    """Боковая панель с навигацией и категориями"""
    
    category_selected = pyqtSignal(str)  # category_id
    add_category_clicked = pyqtSignal()
    load_folder_clicked = pyqtSignal()
    load_files_clicked = pyqtSignal()
    load_templates_clicked = pyqtSignal()  # Импорт шаблонов
    mode_changed = pyqtSignal(str)  # "photo" or "video"
    prev_image_clicked = pyqtSignal()  # Предыдущее изображение
    next_image_clicked = pyqtSignal()  # Следующее изображение
    pixel_ratio_changed = pyqtSignal(float)  # Изменение соотношения пикселей
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent, border_radius=0)
        self._theme_manager = ThemeManager()
        self._current_mode = "photo"
        self._collapsed = False
        self._min_width = 250  # Минимальная ширина для корректного отображения всех элементов (увеличена для категорий)
        # Убираем максимальную ширину - sidebar будет расширяться через splitter при необходимости
        
        self._setup_ui()
        self._apply_theme()
        
        # Устанавливаем только минимальную ширину, максимальную контролирует splitter
        self.setMinimumWidth(self._min_width)
    
    def _setup_ui(self):
        """Создание интерфейса sidebar"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)  # Немного уменьшаем отступы для экономии места
        
        # Заголовок
        self._title_label = QLabel("FastenAI")
        layout.addWidget(self._title_label)
        
        # Разделитель
        separator = QFrame()
        separator.setFrameShape(FrameHLine)
        separator.setFrameShadow(FrameSunken)
        layout.addWidget(separator)
        
        # Режимы работы
        mode_layout = QHBoxLayout()
        self._btn_photo = QPushButton("📸 Фото")
        self._btn_video = QPushButton("🎥 Видео")
        
        self._btn_photo.setCheckable(True)
        self._btn_video.setCheckable(True)
        self._btn_photo.setChecked(True)
        
        self._btn_photo.clicked.connect(lambda: self._set_mode("photo"))
        self._btn_video.clicked.connect(lambda: self._set_mode("video"))
        
        mode_layout.addWidget(self._btn_photo)
        mode_layout.addWidget(self._btn_video)
        layout.addLayout(mode_layout)
        
        # Кнопки загрузки (с сокращенным текстом для экономии места)
        self._btn_load_folder = QPushButton("📁 Открыть папку")
        self._btn_load_folder.setToolTip("Открыть папку с изображениями")
        self._btn_load_files = QPushButton("📄 Открыть файлы")
        self._btn_load_files.setToolTip("Открыть файлы изображений")
        self._btn_load_templates = QPushButton("📋 Импорт шаблонов")
        self._btn_load_templates.setToolTip("Импорт шаблонов из Polinom:MDM")
        
        self._btn_load_folder.clicked.connect(self.load_folder_clicked.emit)
        self._btn_load_files.clicked.connect(self.load_files_clicked.emit)
        self._btn_load_templates.clicked.connect(self.load_templates_clicked.emit)
        
        layout.addWidget(self._btn_load_folder)
        layout.addWidget(self._btn_load_files)
        layout.addWidget(self._btn_load_templates)
        
        # Разделитель
        separator2 = QFrame()
        separator2.setFrameShape(FrameHLine)
        layout.addWidget(separator2)
        
        # Навигация по изображениям
        nav_layout = QHBoxLayout()
        self._btn_prev = QPushButton("⬅️")
        self._btn_next = QPushButton("➡️")
        
        self._btn_prev.setFixedHeight(32)
        self._btn_next.setFixedHeight(32)
        self._btn_prev.setToolTip("Предыдущее изображение (← или Backspace)")
        self._btn_next.setToolTip("Следующее изображение (→ или Space)")
        
        self._btn_prev.clicked.connect(self.prev_image_clicked.emit)
        self._btn_next.clicked.connect(self.next_image_clicked.emit)
        
        nav_layout.addWidget(self._btn_prev)
        nav_layout.addWidget(self._btn_next)
        layout.addLayout(nav_layout)
        
        # Параметр соотношения пикселей (компактная версия)
        ratio_layout = QHBoxLayout()  # Горизонтальный layout для компактности
        ratio_label = QLabel("Мм/пикс:")
        ratio_label.setToolTip("Соотношение миллиметров на пиксель для измерений")
        self._ratio_spin = QDoubleSpinBox()
        self._ratio_spin.setRange(0.000001, 100.0)
        self._ratio_spin.setDecimals(6)
        self._ratio_spin.setSingleStep(0.01)
        self._ratio_spin.setValue(0.14)  # Значение по умолчанию
        self._ratio_spin.valueChanged.connect(self.pixel_ratio_changed.emit)
        self._ratio_spin.setToolTip("Соотношение миллиметров на пиксель для измерений")
        self._ratio_spin.setMinimumWidth(80)  # Фиксированная минимальная ширина для спинбокса
        
        ratio_layout.addWidget(ratio_label)
        ratio_layout.addWidget(self._ratio_spin, stretch=1)
        layout.addLayout(ratio_layout)
        
        # Разделитель
        separator3 = QFrame()
        separator3.setFrameShape(FrameHLine)
        layout.addWidget(separator3)
        
        # Заголовок категорий
        cat_header = QHBoxLayout()
        cat_header.setContentsMargins(0, 4, 0, 4)  # Вертикальные отступы для заголовка
        self._cat_label = QLabel("Категории")
        self._cat_label.setMinimumHeight(24)  # Минимальная высота для заголовка
        self._cat_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        
        self._btn_add_category = QPushButton("+")
        self._btn_add_category.setFixedSize(24, 24)
        self._btn_add_category.clicked.connect(self.add_category_clicked.emit)
        
        cat_header.addWidget(self._cat_label)
        cat_header.addStretch()
        cat_header.addWidget(self._btn_add_category)
        layout.addLayout(cat_header)
        
        # Список категорий
        self._categories_list = QListWidget()
        self._categories_list.setSpacing(2)  # Отступ между элементами списка
        self._categories_list.itemClicked.connect(self._on_category_clicked)
        layout.addWidget(self._categories_list, stretch=1)
    
    def _set_mode(self, mode: str):
        """Установить режим работы"""
        self._current_mode = mode
        self._btn_photo.setChecked(mode == "photo")
        self._btn_video.setChecked(mode == "video")
        self.mode_changed.emit(mode)
    
    def resizeEvent(self, event):
        """Обработка изменения размера sidebar - обновляем текст категорий"""
        super().resizeEvent(event)
        # Обновляем текст во всех элементах категорий при изменении размера
        self._update_categories_text()
    
    def _on_category_clicked(self, item: QListWidgetItem):
        """Обработка клика по категории"""
        widget = self._categories_list.itemWidget(item)
        if isinstance(widget, CategoryListItem):
            self.category_selected.emit(widget.category.id)
    
    def update_categories(self, categories: List[Category]):
        """Обновить список категорий"""
        self._categories_list.clear()
        
        for category in categories:
            item = QListWidgetItem()
            widget = CategoryListItem(category, self._categories_list)
            # Устанавливаем достаточную минимальную высоту для элемента
            size_hint = widget.sizeHint()
            item.setSizeHint(QSize(size_hint.width(), max(size_hint.height(), 32)))
            
            self._categories_list.addItem(item)
            self._categories_list.setItemWidget(item, widget)
        
        # После добавления всех элементов обновляем elided текст для корректного отображения
        # Делаем это через QTimer чтобы дождаться когда виджеты получат реальный размер
        # Используем несколько попыток с увеличивающейся задержкой
        QTimer.singleShot(50, self._update_categories_text)
        QTimer.singleShot(200, self._update_categories_text)
    
    def _update_categories_text(self):
        """Обновить текст во всех элементах категорий после получения ими реального размера"""
        for i in range(self._categories_list.count()):
            item = self._categories_list.item(i)
            widget = self._categories_list.itemWidget(item)
            if isinstance(widget, CategoryListItem):
                # Принудительно обновляем геометрию перед расчетом
                widget.updateGeometry()
                widget._update_elided_text()
    
    def _apply_theme(self):
        """Применить тему к sidebar"""
        theme = self._theme_manager.get_theme()
        
        # Применяем стили к кнопкам - улучшена контрастность
        button_style = f"""
            QPushButton {{
                background-color: {theme.surface};
                color: {theme.text_primary};
                border: 1px solid {theme.border};
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 13px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: {theme.surface_hover};
                border-color: {theme.accent};
            }}
            QPushButton:checked {{
                background-color: {theme.accent};
                color: white;
                border-color: {theme.accent};
            }}
        """
        
        # Специальный стиль для кнопки добавления категории (маленькая)
        add_btn_style = f"""
            QPushButton {{
                background-color: {theme.surface};
                color: {theme.text_primary};
                border: 1px solid {theme.border};
                border-radius: 4px;
                font-size: 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {theme.accent};
                color: white;
                border-color: {theme.accent};
            }}
        """
        
        for btn in [self._btn_photo, self._btn_video, self._btn_load_folder, 
                    self._btn_load_files, self._btn_load_templates, self._btn_prev, self._btn_next]:
            btn.setStyleSheet(button_style)
        
        self._btn_add_category.setStyleSheet(add_btn_style)
        
        # Стили для списка (важно: альтернативный фон для четных строк)
        list_style = f"""
            QListWidget {{
                background-color: {theme.background};
                border: none;
                color: {theme.text_primary};
                outline: none;
            }}
            QListWidget::item {{
                background-color: transparent;
                border-radius: 4px;
                margin: 1px;
                padding: 2px;
                min-height: 32px;
            }}
            QListWidget::item:hover {{
                background-color: {theme.surface_hover};
            }}
            QListWidget::item:selected {{
                background-color: {theme.accent};
                color: white;
            }}
        """
        self._categories_list.setStyleSheet(list_style)
        
        # Стили для QDoubleSpinBox (соотношение) - используем surface в светлой теме
        spinbox_bg = theme.surface
        
        spinbox_style = f"""
            QDoubleSpinBox {{
                background-color: {spinbox_bg};
                color: {theme.text_primary};
                border: 1px solid {theme.border};
                border-radius: 4px;
                padding: 4px;
                font-size: 11px;
            }}
            QDoubleSpinBox:hover {{
                border-color: {theme.accent};
                background-color: {theme.surface_hover};
            }}
            QDoubleSpinBox:focus {{
                border-color: {theme.accent};
                background-color: {theme.surface_hover};
            }}
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
                background-color: transparent;
                border: none;
                width: 16px;
            }}
            QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {{
                background-color: {theme.surface_hover};
            }}
        """
        self._ratio_spin.setStyleSheet(spinbox_style)
        
        # Стили для заголовков (прозрачный фон)
        title_style = f"color: {theme.text_primary}; font-size: 18px; font-weight: bold; background-color: transparent;"
        cat_title_style = f"color: {theme.text_primary}; font-size: 14px; font-weight: bold; background-color: transparent;"
        
        self._title_label.setStyleSheet(title_style)
        self._cat_label.setStyleSheet(cat_title_style)
        
        # Обновляем фон GlassCard
        self._update_background_style()
        
        # Стили для разделителей (улучшена видимость)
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
