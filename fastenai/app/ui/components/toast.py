from __future__ import annotations

from typing import Optional
from ..compat import (
    QWidget, QLabel, QHBoxLayout, Qt, QPropertyAnimation, 
    QEasingCurve, QTimer, pyqtProperty, QPainter, QColor, QBrush,
    EasingOutCubic, EasingInCubic, FramelessWindowHint, WindowStaysOnTopHint,
    WA_TranslucentBackground
)

from ..themes.theme_manager import ThemeManager


class Toast(QWidget):
    """Toast уведомление с анимацией появления/исчезновения"""
    
    def __init__(self, message: str, duration: int = 3000, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._theme_manager = ThemeManager()
        self._message = message
        self._duration = duration
        
        self.setWindowFlags(FramelessWindowHint | WindowStaysOnTopHint)
        self.setAttribute(WA_TranslucentBackground)
        
        self._setup_ui()
        self._setup_animations()
        self._apply_theme()
    
    def _setup_ui(self):
        """Создание UI toast"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        
        self._label = QLabel(self._message)
        self._label.setWordWrap(True)
        layout.addWidget(self._label)
        
        self.setFixedHeight(48)
    
    def _setup_animations(self):
        """Настройка анимаций"""
        # Анимация появления (fade in + slide down)
        self._fade_anim = QPropertyAnimation(self, b"opacity")
        self._fade_anim.setDuration(300)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setEasingCurve(EasingOutCubic)
        
        # Анимация исчезновения
        self._fade_out_anim = QPropertyAnimation(self, b"opacity")
        self._fade_out_anim.setDuration(250)
        self._fade_out_anim.setStartValue(1.0)
        self._fade_out_anim.setEndValue(0.0)
        self._fade_out_anim.setEasingCurve(EasingInCubic)
        self._fade_out_anim.finished.connect(self.deleteLater)
        
        # Таймер для автоматического закрытия
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
    
    def _apply_theme(self):
        """Применить тему"""
        theme = self._theme_manager.get_theme()
        self._label.setStyleSheet(f"color: {theme.text_primary}; font-size: 13px; background: transparent;")
    
    def paintEvent(self, event):
        """Отрисовка фона с закругленными углами"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        theme = self._theme_manager.get_theme()
        surface_color = self._parse_color(theme.surface)
        border_color = self._parse_color(theme.border)
        
        # Фон
        painter.setBrush(QBrush(surface_color))
        painter.setPen(border_color)
        
        rect = self.rect().adjusted(1, 1, -1, -1)
        painter.drawRoundedRect(rect, 8, 8)
    
    def _parse_color(self, color_str: str) -> QColor:
        """Парсинг цвета"""
        if color_str.startswith("rgba"):
            import re
            match = re.match(r"rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)", color_str)
            if match:
                r, g, b, a = map(float, match.groups())
                return QColor(int(r), int(g), int(b), int(a * 255))
        elif color_str.startswith("#"):
            return QColor(color_str)
        return QColor(255, 255, 255, 230)
    
    def showEvent(self, event):
        """При показе запустить анимацию"""
        super().showEvent(event)
        self._fade_anim.start()
        if self._duration > 0:
            self._timer.start(self._duration)
    
    def _fade_out(self):
        """Начать анимацию исчезновения"""
        self._fade_out_anim.start()
    
    def get_opacity(self) -> float:
        """Получить текущую прозрачность"""
        return self.windowOpacity()
    
    def set_opacity(self, value: float):
        """Установить прозрачность"""
        self.setWindowOpacity(value)
    
    opacity = pyqtProperty(float, get_opacity, set_opacity)


class ToastManager:
    """Менеджер для показа toast уведомлений"""
    
    def __init__(self, parent_widget: QWidget):
        self._parent = parent_widget
        self._toasts: list[Toast] = []
        self._vertical_offset = 20
        self._horizontal_offset = 20
    
    def show(self, message: str, duration: int = 3000):
        """Показать toast уведомление"""
        toast = Toast(message, duration, self._parent)
        
        # Позиционирование (сверху справа)
        parent_rect = self._parent.geometry() if self._parent else None
        if parent_rect:
            x = parent_rect.right() - toast.width() - self._horizontal_offset
            y = parent_rect.top() + self._vertical_offset + len(self._toasts) * (toast.height() + 10)
        else:
            x = 800
            y = 50 + len(self._toasts) * 60
        
        toast.move(x, y)
        toast.show()
        
        self._toasts.append(toast)
        toast.destroyed.connect(lambda: self._toasts.remove(toast) if toast in self._toasts else None)
