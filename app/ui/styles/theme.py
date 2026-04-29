from __future__ import annotations

from PyQt6.QtWidgets import QApplication


STYLESHEET = """
QMainWindow, QDialog, QWidget {
    background-color: #FAFAF8;
    color: #1A1A1A;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}

QMenuBar {
    background-color: #F0EBE3;
    border-bottom: 1px solid #D8D0C8;
    padding: 2px 4px;
}
QMenuBar::item:selected {
    background-color: #4A90D9;
    color: #FFFFFF;
    border-radius: 4px;
}
QMenu {
    background-color: #FAFAF8;
    border: 1px solid #D8D0C8;
    border-radius: 6px;
    padding: 4px;
}
QMenu::item:selected {
    background-color: #4A90D9;
    color: #FFFFFF;
    border-radius: 4px;
}

QTabWidget::pane {
    border: 1px solid #D8D0C8;
    border-radius: 6px;
    background-color: #FAFAF8;
}
QTabBar::tab {
    background-color: #F0EBE3;
    border: 1px solid #D8D0C8;
    border-bottom: none;
    padding: 6px 18px;
    border-radius: 6px 6px 0 0;
    color: #555555;
    font-weight: 500;
}
QTabBar::tab:selected {
    background-color: #FAFAF8;
    color: #1A1A1A;
    font-weight: 600;
}
QTabBar::tab:hover:!selected {
    background-color: #E8E0D8;
}

QPushButton {
    background-color: #F0EBE3;
    border: 1px solid #C8C0B8;
    border-radius: 6px;
    padding: 5px 14px;
    color: #1A1A1A;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #E8E0D8;
    border-color: #4A90D9;
}
QPushButton:pressed {
    background-color: #D8D0C8;
}
QPushButton:disabled {
    background-color: #F5F5F3;
    color: #AAAAAA;
    border-color: #E0E0DC;
}
QPushButton#primary {
    background-color: #4A90D9;
    color: #FFFFFF;
    border-color: #3A80C9;
}
QPushButton#primary:hover {
    background-color: #3A80C9;
}
QPushButton#primary:disabled {
    background-color: #A0C4E8;
    border-color: #A0C4E8;
}
QPushButton#danger {
    background-color: #E05555;
    color: #FFFFFF;
    border-color: #C04040;
}
QPushButton#danger:hover {
    background-color: #C04040;
}

QLabel {
    background-color: transparent;
    color: #1A1A1A;
}
QLabel#hint {
    color: #888888;
    font-size: 12px;
}
QLabel#card {
    background-color: #F0EBE3;
    border: 1px solid #D8D0C8;
    border-radius: 8px;
    padding: 12px;
    font-size: 20px;
    font-weight: 600;
}

QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #C8C0B8;
    border-radius: 5px;
    padding: 4px 8px;
    color: #1A1A1A;
    selection-background-color: #4A90D9;
}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #4A90D9;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #C8C0B8;
    selection-background-color: #4A90D9;
    selection-color: #FFFFFF;
}

QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #D8D0C8;
    border-radius: 6px;
    gridline-color: #E8E0D8;
    alternate-background-color: #F7F4F0;
}
QHeaderView::section {
    background-color: #F0EBE3;
    border: none;
    border-right: 1px solid #D8D0C8;
    border-bottom: 1px solid #D8D0C8;
    padding: 5px 8px;
    font-weight: 600;
}
QTableWidget::item:selected {
    background-color: #C8DEFA;
    color: #1A1A1A;
}

QListWidget {
    background-color: #FFFFFF;
    border: 1px solid #D8D0C8;
    border-radius: 6px;
}
QListWidget::item:hover {
    background-color: #F0EBE3;
}
QListWidget::item:selected {
    background-color: #C8DEFA;
    color: #1A1A1A;
}

QStatusBar {
    background-color: #F0EBE3;
    border-top: 1px solid #D8D0C8;
    color: #555555;
    font-size: 12px;
}

QSplitter::handle {
    background-color: #D8D0C8;
    width: 2px;
    height: 2px;
}

QCheckBox {
    spacing: 6px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #C8C0B8;
    border-radius: 3px;
    background-color: #FFFFFF;
}
QCheckBox::indicator:checked {
    background-color: #4A90D9;
    border-color: #4A90D9;
}

QScrollBar:vertical {
    background: #F0EBE3;
    width: 8px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #C8C0B8;
    border-radius: 4px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: #4A90D9;
}
QScrollBar::add-line, QScrollBar::sub-line {
    height: 0;
}
"""


def apply_theme(app: QApplication) -> None:
    app.setStyleSheet(STYLESHEET)
