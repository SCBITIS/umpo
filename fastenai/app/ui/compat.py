"""
Модуль импортов PyQt6
"""

from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot, pyqtProperty, QPoint, QSize, QMetaObject, Q_ARG, QPropertyAnimation, QEasingCurve, QTimer
from PyQt6.QtGui import (
    QImage, QPixmap, QWheelEvent, QMouseEvent, QPainter, 
    QColor, QBrush, QPen, QFont, QShortcut, QKeySequence, QFontMetrics
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
    QMainWindow, QFileDialog, QMessageBox, QStatusBar,
    QDoubleSpinBox, QListWidget, QListWidgetItem, QScrollArea,
    QDialog, QLineEdit, QComboBox, QColorDialog, QSplitter, QDialogButtonBox
)

# Алиасы для PyQt6 enum
ItemDataRole = Qt.ItemDataRole
MouseButton = Qt.MouseButton
CursorShape = Qt.CursorShape
AspectRatioMode = Qt.AspectRatioMode
DragMode = QGraphicsView.DragMode
ViewportAnchor = QGraphicsView.ViewportAnchor
SelectionBehavior = QTableWidget.SelectionBehavior
EditTrigger = QTableWidget.EditTrigger
ResizeMode = QHeaderView.ResizeMode
StandardButton = QMessageBox.StandardButton
ToolBarArea = Qt.ToolBarArea
ConnectionType = Qt.ConnectionType
PenStyle = Qt.PenStyle
BrushStyle = Qt.BrushStyle

# QEasingCurve.Type
EasingOutCubic = QEasingCurve.Type.OutCubic
EasingInCubic = QEasingCurve.Type.InCubic

# Window flags
FramelessWindowHint = Qt.WindowType.FramelessWindowHint
WindowStaysOnTopHint = Qt.WindowType.WindowStaysOnTopHint

# Widget attributes
WA_TranslucentBackground = Qt.WidgetAttribute.WA_TranslucentBackground

# QFrame enums
FrameHLine = QFrame.Shape.HLine
FrameSunken = QFrame.Shadow.Sunken

# Alignment
AlignCenter = Qt.AlignmentFlag.AlignCenter

# TextElideMode
TextElideMode = Qt.TextElideMode
ElideRight = Qt.TextElideMode.ElideRight

# Алиасы для Qt.Key
Key_Space = Qt.Key.Key_Space
Key_Backspace = Qt.Key.Key_Backspace
Key_Left = Qt.Key.Key_Left
Key_Right = Qt.Key.Key_Right

__all__ = [
    'Qt', 'pyqtSignal', 'pyqtSlot', 'QPoint', 'QSize', 'QMetaObject', 'Q_ARG',
    'QPropertyAnimation', 'QEasingCurve', 'QTimer', 'pyqtProperty',
    'QShortcut', 'QKeySequence',
    'QImage', 'QPixmap', 'QWheelEvent', 'QMouseEvent', 'QPainter',
    'QColor', 'QBrush', 'QPen', 'QFont',
    'QWidget', 'QVBoxLayout', 'QHBoxLayout', 'QPushButton', 'QLabel',
    'QTableWidget', 'QTableWidgetItem', 'QHeaderView', 'QFrame',
    'QGraphicsView', 'QGraphicsScene', 'QGraphicsPixmapItem',
    'QMainWindow', 'QFileDialog', 'QMessageBox', 'QStatusBar',
    'QDoubleSpinBox', 'QListWidget', 'QListWidgetItem', 'QScrollArea',
    'QDialog', 'QLineEdit', 'QComboBox', 'QColorDialog', 'QSplitter', 'QDialogButtonBox',
    'ItemDataRole', 'MouseButton', 'CursorShape', 'AspectRatioMode',
    'DragMode', 'ViewportAnchor', 'SelectionBehavior', 'EditTrigger',
    'ResizeMode', 'StandardButton', 'ToolBarArea', 'ConnectionType',
    'PenStyle', 'BrushStyle',
    'EasingOutCubic', 'EasingInCubic',
    'FramelessWindowHint', 'WindowStaysOnTopHint', 'WA_TranslucentBackground',
    'FrameHLine', 'FrameSunken',
    'AlignCenter',
    'TextElideMode', 'ElideRight',
    'Key_Space', 'Key_Backspace', 'Key_Left', 'Key_Right',
    'QFontMetrics'
]
