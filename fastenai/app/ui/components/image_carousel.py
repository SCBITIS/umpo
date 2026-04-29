from __future__ import annotations

from typing import Optional, List
from ..compat import (
    QWidget, QHBoxLayout, QPushButton, QLabel, QScrollArea,
    Qt, pyqtSignal, QSize, MouseButton
)

from ..themes.theme_manager import ThemeManager


class ImageThumbnail(QWidget):
    """Миниатюра изображения для карусели"""
    
    clicked = pyqtSignal(int)  # index
    
    def __init__(self, index: int, thumbnail_path: str, is_selected: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._index = index
        self._thumbnail_path = thumbnail_path
        self._is_selected = is_selected
        self._theme_manager = ThemeManager()
        
        self.setFixedSize(80, 60)
        self._apply_theme()
    
    def mousePressEvent(self, event):
        """Обработка клика"""
        if event.button() == MouseButton.LeftButton:
            self.clicked.emit(self._index)
    
    def _apply_theme(self):
        """Применить тему"""
        theme = self._theme_manager.get_theme()
        border_color = theme.accent if self._is_selected else theme.border
        self.setStyleSheet(f"""
            ImageThumbnail {{
                border: 2px solid {border_color};
                border-radius: 4px;
                background-color: {theme.surface};
            }}
        """)


class ImageCarousel(QWidget):
    """Карусель миниатюр изображений для навигации"""
    
    thumbnail_clicked = pyqtSignal(int)  # index
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._theme_manager = ThemeManager()
        self._thumbnails: List[ImageThumbnail] = []
        self._current_index = -1
        
        self._setup_ui()
        self._apply_theme()
    
    def _setup_ui(self):
        """Создание UI карусели"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)
        
        # Scroll area для миниатюр
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        
        self._container = QWidget()
        self._container_layout = QHBoxLayout(self._container)
        self._container_layout.setContentsMargins(0, 0, 0, 0)
        self._container_layout.setSpacing(8)
        
        self._scroll.setWidget(self._container)
        layout.addWidget(self._scroll)
    
    def set_images(self, image_paths: List[str], current_index: int = 0):
        """Установить список изображений"""
        # Очистить старые миниатюры
        for thumb in self._thumbnails:
            thumb.deleteLater()
        self._thumbnails.clear()
        
        # Создать новые миниатюры
        for idx, path in enumerate(image_paths):
            thumb = ImageThumbnail(idx, path, is_selected=(idx == current_index))
            thumb.clicked.connect(self._on_thumbnail_clicked)
            self._thumbnails.append(thumb)
            self._container_layout.addWidget(thumb)
        
        self._current_index = current_index
    
    def set_current_index(self, index: int):
        """Установить текущий индекс"""
        if 0 <= index < len(self._thumbnails):
            # Обновить выделение
            for i, thumb in enumerate(self._thumbnails):
                thumb._is_selected = (i == index)
                thumb._apply_theme()
            
            self._current_index = index
            
            # Прокрутить к текущей миниатюре
            if self._thumbnails:
                thumb = self._thumbnails[index]
                self._scroll.ensureWidgetVisible(thumb)
    
    def _on_thumbnail_clicked(self, index: int):
        """Обработка клика по миниатюре"""
        self.set_current_index(index)
        self.thumbnail_clicked.emit(index)
    
    def _apply_theme(self):
        """Применить тему"""
        theme = self._theme_manager.get_theme()
        self._scroll.setStyleSheet(f"""
            QScrollArea {{
                border: 1px solid {theme.border};
                border-radius: 6px;
                background-color: {theme.surface};
            }}
            QScrollBar:horizontal {{
                background: {theme.surface};
                height: 8px;
                border-radius: 4px;
            }}
            QScrollBar::handle:horizontal {{
                background: {theme.accent};
                border-radius: 4px;
                min-width: 20px;
            }}
        """)
