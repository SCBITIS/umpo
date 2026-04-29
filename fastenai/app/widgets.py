from __future__ import annotations

from typing import List, Tuple
import os
import cv2
import numpy as np

from PyQt5.QtCore import Qt, pyqtSignal, QPointF
from PyQt5.QtGui import QImage, QPixmap, QWheelEvent, QMouseEvent
from PyQt5.QtWidgets import (
    QLabel, QTableWidget, QTableWidgetItem, QWidget, QVBoxLayout, QHeaderView,
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem
)

from ..core.domain.models import Category, SessionState, FrameResult


class ImageView(QGraphicsView):
    dropped_paths = pyqtSignal(list)  # list[str]

    def __init__(self):
        super().__init__()
        self.setMinimumSize(800, 600)
        self.setStyleSheet("background-color: #111; border: 1px solid #333;")
        self.setAcceptDrops(True)
        
        # Настройка сцены
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._pixmap_item = None
        
        # Настройка отображения
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        
        # Состояние для перетаскивания
        self._pan_start = None
        self._pan_button = Qt.LeftButton
        
        # Сохранение оригинального изображения
        self._original_pixmap = None
        
        # Флаг режима автоматической подгонки (fit to view)
        self._auto_fit_mode = True

    def set_image_bgr(self, image_bgr: np.ndarray) -> None:
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        qimg = QImage(rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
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
        self.fitInView(self._pixmap_item, Qt.KeepAspectRatio)
        self._auto_fit_mode = True

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Зум колесиком мыши"""
        if self._pixmap_item is None:
            return
        
        # Выход из режима автоматической подгонки при зуме
        self._auto_fit_mode = False
        
        # Коэффициент зума
        zoom_factor = 1.15
        if event.angleDelta().y() < 0:
            zoom_factor = 1.0 / zoom_factor
        
        # Применяем зум относительно позиции мыши
        self.scale(zoom_factor, zoom_factor)
        
        # Ограничиваем зум (не слишком маленький, не слишком большой)
        current_scale = self.transform().m11()
        if current_scale < 0.1:
            self.resetTransform()
            self.fitInView(self._pixmap_item, Qt.KeepAspectRatio)
            self._auto_fit_mode = True
        elif current_scale > 10.0:
            # Откатываем последний зум если превысили максимум
            self.scale(1.0 / zoom_factor, 1.0 / zoom_factor)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Начало перетаскивания"""
        if event.button() == self._pan_button and self._pixmap_item is not None:
            self._pan_start = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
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
            self.setCursor(Qt.ArrowCursor)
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
            self.fitInView(self._pixmap_item, Qt.KeepAspectRatio)
        
        super().resizeEvent(event)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.accept()
        else:
            e.ignore()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        paths = [u.toLocalFile() for u in urls]
        # поддержим drop папки и файлов
        out = []
        for p in paths:
            if os.path.isdir(p):
                out.append(p)
            elif os.path.isfile(p):
                out.append(p)
        if out:
            self.dropped_paths.emit(out)


class CategoriesTable(QTableWidget):
    """
    Колонки:
    0 Name
    1 Class
    2 Rule
    3 Live
    4 Total
    5 Color (текстом)
    """
    def __init__(self):
        super().__init__(0, 6)
        self.setHorizontalHeaderLabels(["Имя", "Класс", "Правило", "Текущее", "Всего", "Цвет"])
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.setSelectionBehavior(self.SelectRows)
        self.setEditTriggers(self.NoEditTriggers)

    def selected_category_id(self) -> str | None:
        sel = self.selectionModel().selectedRows()
        if not sel:
            return None
        row = sel[0].row()
        item = self.item(row, 0)
        if item is None:
            return None
        return item.data(Qt.UserRole)

    def render(self, state: SessionState, live_counts: dict[str, int] | None = None) -> None:
        live_counts = live_counts or {}
        self.setRowCount(0)

        for c in state.categories:
            state.ensure_category(c)
            counters = state.counters[c.id]
            live = int(live_counts.get(c.id, 0))
            total = int(counters.committed_total)

            row = self.rowCount()
            self.insertRow(row)

            it_name = QTableWidgetItem(c.name)
            it_name.setData(Qt.UserRole, c.id)
            self.setItem(row, 0, it_name)

            # Перевод английских названий классов на русские для отображения
            class_name_display = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}.get(c.class_name, c.class_name)
            self.setItem(row, 1, QTableWidgetItem(class_name_display))
            self.setItem(row, 2, QTableWidgetItem(_rule_summary(c)))
            self.setItem(row, 3, QTableWidgetItem(str(live)))
            self.setItem(row, 4, QTableWidgetItem(str(total)))

            b, g, r = c.color_bgr
            self.setItem(row, 5, QTableWidgetItem(f"BGR({b},{g},{r})"))


def _rule_summary(cat: Category) -> str:
    if cat.rule_id == "bolt_size":
        L = cat.rule_params.get("nominal_length_mm")
        W = cat.rule_params.get("nominal_width_mm")
        tL = cat.rule_params.get("tol_length_mm", 0.5)
        tW = cat.rule_params.get("tol_width_mm", 0.5)
        return f"L={L}±{tL}, W={W}±{tW}"
    if cat.rule_id == "stub_all_class":
        return "Все объекты класса"
    return cat.rule_id
