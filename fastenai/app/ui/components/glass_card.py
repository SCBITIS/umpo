from __future__ import annotations

from typing import Optional
from ..compat import QWidget, Qt, QPainter, QColor, QBrush, QPen, WA_TranslucentBackground, PenStyle

from ..themes.theme_manager import ThemeManager


class GlassCard(QWidget):
    """Виджет с эффектом glassmorphism (полупрозрачный фон)"""
    
    def __init__(self, parent: Optional[QWidget] = None, border_radius: int = 12):
        super().__init__(parent)
        self._border_radius = border_radius
        self._theme_manager = ThemeManager()
        
        # Устанавливаем фон через стили
        self._update_background_style()
        self.setAttribute(WA_TranslucentBackground, False)
        self.setAutoFillBackground(False)  # Отключаем авто-заливку, будем рисовать вручную
    
    def _update_background_style(self):
        """Обновить стиль фона виджета"""
        theme = self._theme_manager.get_theme()
        self.setStyleSheet(f"background-color: {theme.background};")
    
    def apply_theme(self):
        """Применить тему (вызывается извне при переключении темы)"""
        self._update_background_style()
        self.update()  # Перерисовать
    
    def paintEvent(self, event):
        """Отрисовка полупрозрачного фона с закругленными углами"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        theme = self._theme_manager.get_theme()
        
        # Извлечение RGB из строки rgba или hex
        surface_color = self._parse_color(theme.surface)
        border_color = self._parse_color(theme.border)
        bg_color = self._parse_color(theme.background)
        
        # Сначала заливаем фон родителя
        painter.setBrush(QBrush(bg_color))
        painter.setPen(PenStyle.NoPen)
        painter.drawRect(self.rect())
        
        # Затем рисуем полупрозрачный фон
        painter.setBrush(QBrush(surface_color))
        
        # Рамка
        pen = QPen(border_color, 1)
        painter.setPen(pen)
        
        # Рисуем закругленный прямоугольник
        if self._border_radius > 0:
            rect = self.rect().adjusted(1, 1, -1, -1)
            painter.drawRoundedRect(rect, self._border_radius, self._border_radius)
        else:
            # Для border_radius=0 просто прямоугольник
            painter.drawRect(self.rect())
    
    def _parse_color(self, color_str: str) -> QColor:
        """Парсинг цвета из строки rgba(...) или #hex"""
        if color_str.startswith("rgba"):
            # Извлекаем значения из rgba(255, 255, 255, 0.05)
            import re
            match = re.match(r"rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)", color_str)
            if match:
                r, g, b, a = map(float, match.groups())
                return QColor(int(r), int(g), int(b), int(a * 255))
        elif color_str.startswith("#"):
            return QColor(color_str)
        
        # Fallback
        return QColor(255, 255, 255, 13)  # rgba(255,255,255,0.05)
