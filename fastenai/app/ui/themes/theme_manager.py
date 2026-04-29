from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class Theme:
    """Базовая тема с цветовой палитрой"""
    name: str
    background: str
    surface: str
    surface_hover: str
    text_primary: str
    text_secondary: str
    accent: str
    accent_hover: str
    border: str
    border_light: str
    success: str
    warning: str
    error: str


# Темная тема удалена - используется только светлая тема


class LightTheme(Theme):
    """Светлая тема"""
    def __init__(self):
        super().__init__(
            name="light",
            background="#F8FAFC",
            surface="rgba(255, 255, 255, 0.9)",
            surface_hover="rgba(255, 255, 255, 1.0)",
            text_primary="#1F2937",
            text_secondary="#4B5563",  # Сделал темнее для лучшей видимости
            accent="#4F46E5",
            accent_hover="#6366F1",
            border="rgba(0, 0, 0, 0.12)",
            border_light="rgba(0, 0, 0, 0.06)",
            success="#059669",
            warning="#D97706",
            error="#DC2626"
        )


class ThemeManager:
    """Менеджер тем - использует только светлую тему"""
    
    _instance = None
    _themes: Dict[str, Theme] = {
        "light": LightTheme()
    }
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._current = "light"
        return cls._instance
    
    def __init__(self):
        if not hasattr(self, '_current'):
            self._current = "light"
    
    def get_theme(self) -> Theme:
        """Получить текущую тему (всегда светлая)"""
        return self._themes["light"]
    
    def set_theme(self, name: str):
        """Установить тему (только light поддерживается)"""
        # Игнорируем попытки установить темную тему
        pass
    
    def toggle_theme(self):
        """Переключение темы отключено - всегда используется светлая"""
        return "light"
    
    def get_color(self, role: str) -> str:
        """Получить цвет по роли (для совместимости)"""
        theme = self.get_theme()
        return getattr(theme, role, theme.background)
