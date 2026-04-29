from __future__ import annotations

from typing import Optional
from ..compat import (
    QWidget, QVBoxLayout, QLabel, Qt, QPropertyAnimation, QEasingCurve, 
    pyqtProperty, QPainter, QColor, QBrush, QPen, QFont, BrushStyle, PenStyle
)

from ..themes.theme_manager import ThemeManager


class ProgressIndicator(QWidget):
    """Круглый индикатор прогресса с анимацией"""
    
    def __init__(self, parent: Optional[QWidget] = None, size: int = 40):
        super().__init__(parent)
        self._size = size
        self._progress = 0.0
        self._theme_manager = ThemeManager()
        
        self.setMinimumSize(size, size)
        self.setMaximumSize(size, size)
    
    def set_progress(self, value: float):
        """Установить прогресс (0.0 - 1.0)"""
        self._progress = max(0.0, min(1.0, value))
        self.update()
    
    def paintEvent(self, event):
        """Отрисовка кругового прогресс-бара"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        theme = self._theme_manager.get_theme()
        accent = QColor(theme.accent)
        
        # Фон (полный круг) - используем светло-серый для контраста в светлой теме
        bg_color = QColor("#E5E7EB")
        
        pen = QPen(bg_color, 3)
        painter.setPen(pen)
        painter.setBrush(QBrush(BrushStyle.NoBrush))
        painter.drawEllipse(3, 3, self._size - 6, self._size - 6)
        
        # Прогресс (дуга)
        if self._progress > 0:
            pen = QPen(accent, 3)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            
            # Рисуем дугу (0° = 12 часов, положительное направление = по часовой)
            start_angle = 90 * 16  # 12 часов (в единицах 1/16 градуса)
            span_angle = -int(self._progress * 360 * 16)  # Отрицательное = по часовой
            
            rect = self.rect().adjusted(3, 3, -3, -3)
            painter.drawArc(rect, start_angle, span_angle)


class LinearProgressBar(QWidget):
    """Линейный прогресс-бар с анимацией"""
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._progress = 0.0
        self._theme_manager = ThemeManager()
        
        self.setMinimumHeight(6)
        self.setMaximumHeight(6)
    
    def set_progress(self, value: float):
        """Установить прогресс (0.0 - 1.0)"""
        self._progress = max(0.0, min(1.0, value))
        self.update()
    
    def _apply_theme(self):
        """Применить тему (для перерисовки при изменении темы)"""
        self.update()
    
    def paintEvent(self, event):
        """Отрисовка линейного прогресс-бара"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        theme = self._theme_manager.get_theme()
        accent = QColor(theme.accent)
        
        # Фон прогресс-бара - светло-серый для контраста со светлым фоном
        bg_color = QColor("#E5E7EB")
        
        rect = self.rect()
        
        # Фон
        painter.setBrush(QBrush(bg_color))
        painter.setPen(PenStyle.NoPen)
        painter.drawRoundedRect(rect, 3, 3)
        
        # Прогресс
        if self._progress > 0:
            progress_rect = rect.adjusted(0, 0, -int(rect.width() * (1 - self._progress)), 0)
            painter.setBrush(QBrush(accent))
            painter.drawRoundedRect(progress_rect, 3, 3)


class ProgressWithLabel(QWidget):
    """Прогресс-бар с текстовым лейблом"""
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._theme_manager = ThemeManager()
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        
        self._label = QLabel("Обработка...")
        self._progress_bar = LinearProgressBar()
        
        layout.addWidget(self._label)
        layout.addWidget(self._progress_bar)
        
        self._apply_theme()
    
    def set_text(self, text: str):
        """Установить текст лейбла"""
        self._label.setText(text)
    
    def set_progress(self, value: float, text: Optional[str] = None):
        """Установить прогресс и опционально обновить текст"""
        self._progress_bar.set_progress(value)
        if text is not None:
            self._label.setText(text)
    
    def _apply_theme(self):
        """Применить тему к виджету"""
        theme = self._theme_manager.get_theme()
        self._label.setStyleSheet(f"color: {theme.text_primary}; font-size: 12px; background-color: transparent;")
        # Обновляем тему прогресс-бара (пересоздаем для применения нового фона)
        self._progress_bar._apply_theme() if hasattr(self._progress_bar, '_apply_theme') else None
    
    def apply_theme(self):
        """Применить тему (публичный метод для вызова извне)"""
        self._apply_theme()
