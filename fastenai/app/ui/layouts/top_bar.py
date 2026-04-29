from __future__ import annotations

from typing import Optional
from ..compat import QWidget, QHBoxLayout, QPushButton, QLabel, Qt, pyqtSignal

from ..components.glass_card import GlassCard
from ..themes.theme_manager import ThemeManager


class TopBar(GlassCard):
    """Верхняя компактная панель с действиями"""
    
    theme_toggle_clicked = pyqtSignal()
    settings_clicked = pyqtSignal()
    export_clicked = pyqtSignal()
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent, border_radius=0)
        self._theme_manager = ThemeManager()
        
        self._setup_ui()
        self._apply_theme()
    
    def _setup_ui(self):
        """Создание интерфейса top bar"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)
        
        # Название приложения
        self._title = QLabel("FastenAI")
        layout.addWidget(self._title)
        
        layout.addStretch()
        
        # Кнопка переключения темы удалена - используется только светлая тема
        
        # Кнопка настроек
        self._btn_settings = QPushButton("⚙️")
        self._btn_settings.setFixedSize(32, 32)
        self._btn_settings.setToolTip("Настройки")
        self._btn_settings.clicked.connect(self.settings_clicked.emit)
        
        # Кнопка экспорта
        self._btn_export = QPushButton("📊")
        self._btn_export.setFixedSize(32, 32)
        self._btn_export.setToolTip("Экспорт отчетов")
        self._btn_export.clicked.connect(self.export_clicked.emit)
        
        layout.addWidget(self._btn_settings)
        layout.addWidget(self._btn_export)
    
    def _apply_theme(self):
        """Применить тему к top bar"""
        theme = self._theme_manager.get_theme()
        
        button_style = f"""
            QPushButton {{
                background-color: {theme.surface};
                color: {theme.text_primary};
                border: 1px solid {theme.border};
                border-radius: 6px;
                font-size: 16px;
            }}
            QPushButton:hover {{
                background-color: {theme.surface_hover};
                border-color: {theme.accent};
            }}
        """
        
        for btn in [self._btn_settings, self._btn_export]:
            btn.setStyleSheet(button_style)
        
        self._title.setStyleSheet(f"color: {theme.text_primary}; font-size: 16px; font-weight: bold; background-color: transparent;")
