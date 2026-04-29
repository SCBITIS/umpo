from __future__ import annotations

from typing import Optional
import os
import cv2
import numpy as np

from ..compat import (
    Qt, pyqtSignal, QPoint, QImage, QPixmap, QWheelEvent, QMouseEvent,
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
    MouseButton, AspectRatioMode, DragMode, ViewportAnchor, CursorShape
)

from ..themes.theme_manager import ThemeManager


class ImageView(QGraphicsView):
    """Улучшенный виджет для отображения изображений с zoom/pan и drag&drop"""
    
    dropped_paths = pyqtSignal(list)  # list[str]
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme_manager = ThemeManager()
        
        self.setMinimumSize(800, 600)
        self.setAcceptDrops(True)
        
        # Настройка сцены
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._pixmap_item: Optional[QGraphicsPixmapItem] = None
        
        # Настройка отображения
        self.setDragMode(DragMode.RubberBandDrag)
        self.setTransformationAnchor(ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(ViewportAnchor.AnchorUnderMouse)
        
        # Состояние для перетаскивания
        self._pan_start: Optional[QPoint] = None
        self._pan_button = MouseButton.LeftButton
        
        # Сохранение оригинального изображения
        self._original_pixmap: Optional[QPixmap] = None
        
        # Флаг режима автоматической подгонки (fit to view)
        self._auto_fit_mode = True
        
        self._apply_theme()
    
    def _apply_theme(self):
        """Применить тему к виджету"""
        theme = self._theme_manager.get_theme()
        # Используем цвет фона темы вместо жестко заданного
        self.setStyleSheet(f"""
            QGraphicsView {{
                background-color: {theme.background};
                border: 1px solid {theme.border};
            }}
        """)
    
    def set_image_bgr(self, image_bgr: np.ndarray) -> None:
        """Установить изображение в формате BGR (OpenCV)"""
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        qimg = QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
        pix = QPixmap.fromImage(qimg)
        self._original_pixmap = pix
        
        # Очистка старого изображения
        if self._pixmap_item:
            self._scene.removeItem(self._pixmap_item)
        
        # Добавление нового изображения
        self._pixmap_item = QGraphicsPixmapItem(pix)
        self._scene.addItem(self._pixmap_item)
        self._scene.setSceneRect(self._pixmap_item.boundingRect())
        
        # Сброс трансформации и центрирование
        self.resetTransform()
        self.fitInView(self._pixmap_item, AspectRatioMode.KeepAspectRatio)
        self._auto_fit_mode = True
    
    def wheelEvent(self, event: QWheelEvent) -> None:
        """Зум колесиком мыши"""
        if self._pixmap_item is None:
            return
        
        # Выход из режима автоматической подгонки при зуме
        self._auto_fit_mode = False
        
        # Коэффициент зума
        zoom_factor = 1.15
        delta = event.angleDelta().y()
        if delta < 0:
            zoom_factor = 1.0 / zoom_factor
        
        # Применяем зум относительно позиции мыши
        self.scale(zoom_factor, zoom_factor)
        
        # Ограничиваем зум (не слишком маленький, не слишком большой)
        current_scale = self.transform().m11()
        if current_scale < 0.1:
            self.resetTransform()
            self.fitInView(self._pixmap_item, AspectRatioMode.KeepAspectRatio)
            self._auto_fit_mode = True
        elif current_scale > 10.0:
            # Откатываем последний зум если превысили максимум
            self.scale(1.0 / zoom_factor, 1.0 / zoom_factor)
    
    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Начало перетаскивания"""
        if event.button() == self._pan_button and self._pixmap_item is not None:
            self._pan_start = event.pos()
            self.setCursor(CursorShape.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """Перетаскивание изображения"""
        if self._pan_start is not None and self._pixmap_item is not None:
            # Вычисляем смещение
            delta = event.pos() - self._pan_start
            self._pan_start = event.pos()
            
            # Применяем смещение к view
            h_bar = self.horizontalScrollBar()
            v_bar = self.verticalScrollBar()
            h_bar.setValue(h_bar.value() - delta.x())
            v_bar.setValue(v_bar.value() - delta.y())
            
            event.accept()
        else:
            super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Конец перетаскивания"""
        if event.button() == self._pan_button:
            self._pan_start = None
            self.setCursor(CursorShape.ArrowCursor)
            event.accept()
        else:
            super().mouseReleaseEvent(event)
    
    def resizeEvent(self, event):
        """При изменении размера окна подгоняем изображение, если оно не увеличено"""
        if self._pixmap_item is None:
            super().resizeEvent(event)
            return
        
        # Если мы в режиме автоматической подгонки, обновляем при ресайзе
        if self._auto_fit_mode:
            self.fitInView(self._pixmap_item, AspectRatioMode.KeepAspectRatio)
        
        super().resizeEvent(event)
    
    def dragEnterEvent(self, e):
        """Обработка drag enter события"""
        if e.mimeData().hasUrls():
            e.accept()
        else:
            e.ignore()
    
    def dropEvent(self, e):
        """Обработка drop события"""
        urls = e.mimeData().urls()
        paths = [u.toLocalFile() for u in urls]
        # Поддерживаем drop папки и файлов
        out = []
        for p in paths:
            if os.path.isdir(p):
                out.append(p)
            elif os.path.isfile(p):
                out.append(p)
        if out:
            self.dropped_paths.emit(out)
