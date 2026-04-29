from __future__ import annotations

import platform

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication

BACKGROUND = "#1a1a1a"
SURFACE = "#242424"
SURFACE_ELEVATED = "#2d2d2d"
BORDER = "#3a3a3a"
ACCENT_PRIMARY = "#4f8ef7"
ACCENT_SUCCESS = "#3dba6f"
ACCENT_WARNING = "#e8a63a"
ACCENT_ERROR = "#e05555"
TEXT_PRIMARY = "#e8e8e8"
TEXT_SECONDARY = "#8a8a8a"
TEXT_MUTED = "#5a5a5a"

QSS = f"""
QMainWindow, QWidget {{
    background: {BACKGROUND};
    color: {TEXT_PRIMARY};
}}
QTabWidget::pane {{
    border: 1px solid {BORDER};
    top: -1px;
    background: {SURFACE};
}}
QTabBar::tab {{
    min-height: 34px;
    min-width: 140px;
    background: {SURFACE_ELEVATED};
    border: 1px solid {BORDER};
    padding: 6px 12px;
    color: {TEXT_SECONDARY};
}}
QTabBar::tab:selected {{
    color: {TEXT_PRIMARY};
    border-bottom: 2px solid {ACCENT_PRIMARY};
}}
QPushButton {{
    min-height: 32px;
    background: {SURFACE_ELEVATED};
    border: 1px solid {BORDER};
    padding: 0 12px;
}}
QPushButton:hover {{
    background: #353535;
}}
QPushButton:pressed {{
    background: #202020;
}}
QTableWidget {{
    background: {SURFACE};
    alternate-background-color: #1f1f1f;
    border: 1px solid {BORDER};
    gridline-color: transparent;
    selection-background-color: {ACCENT_PRIMARY};
    selection-color: #ffffff;
}}
QHeaderView::section {{
    background: {SURFACE_ELEVATED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 6px;
}}
QComboBox, QLineEdit {{
    min-height: 32px;
    border: 1px solid {BORDER};
    background: {SURFACE_ELEVATED};
    padding: 0 8px;
}}
QComboBox:focus, QLineEdit:focus {{
    border: 1px solid {ACCENT_PRIMARY};
}}
QListWidget {{
    border: none;
    background: {SURFACE};
}}
QListWidget::item:hover {{
    background: #313131;
}}
QStatusBar {{
    color: {TEXT_MUTED};
    font-size: 11px;
}}
"""


def apply_theme(app: QApplication) -> None:
    """Apply global stylesheet and platform-aware font."""
    app.setStyleSheet(QSS)
    system = platform.system().lower()
    if "windows" in system:
        font_name = "Segoe UI"
    elif "darwin" in system:
        font_name = "SF Pro Text"
    else:
        font_name = "Sans Serif"
    app.setFont(QFont(font_name, 10))
