"""
Диалог импорта шаблонов из Polinom:MDM
"""

from __future__ import annotations

from typing import Optional, List
from ..compat import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QMessageBox, QComboBox, QLineEdit, Qt
)
from ....core.domain.models import Category


class ImportTemplatesDialog(QDialog):
    """Диалог для импорта шаблонов из Polinom:MDM"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Импорт шаблонов из Polinom:MDM")
        self.setMinimumWidth(500)
        
        self._imported_categories: List[Category] = []
        
        self._setup_ui()
    
    def _setup_ui(self):
        """Создание интерфейса диалога"""
        layout = QVBoxLayout(self)
        
        # Выбор источника
        source_label = QLabel("Источник шаблонов:")
        layout.addWidget(source_label)
        
        self._source_combo = QComboBox()
        self._source_combo.addItems(["Файл JSON", "Файл XML", "API Polinom:MDM"])
        self._source_combo.currentIndexChanged.connect(self._on_source_changed)
        layout.addWidget(self._source_combo)
        
        # Поля для файла
        file_layout = QHBoxLayout()
        self._file_path_edit = QLineEdit()
        self._file_path_edit.setPlaceholderText("Выберите файл...")
        self._file_path_btn = QPushButton("Обзор...")
        self._file_path_btn.clicked.connect(self._browse_file)
        
        file_layout.addWidget(self._file_path_edit)
        file_layout.addWidget(self._file_path_btn)
        self._file_path_widget = QLabel()
        file_layout_wrapper = QVBoxLayout()
        file_layout_wrapper.addLayout(file_layout)
        
        # Поля для API
        api_layout = QVBoxLayout()
        api_url_label = QLabel("URL API:")
        self._api_url_edit = QLineEdit()
        self._api_url_edit.setPlaceholderText("https://api.polinom-mdm.com/...")
        
        api_key_label = QLabel("API Key:")
        self._api_key_edit = QLineEdit()
        self._api_key_edit.setPlaceholderText("Введите API ключ...")
        self._api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        
        api_layout.addWidget(api_url_label)
        api_layout.addWidget(self._api_url_edit)
        api_layout.addWidget(api_key_label)
        api_layout.addWidget(self._api_key_edit)
        self._api_widget = QLabel()
        api_layout_wrapper = QVBoxLayout()
        api_layout_wrapper.addLayout(api_layout)
        
        layout.addLayout(file_layout_wrapper)
        layout.addWidget(self._file_path_widget)
        layout.addLayout(api_layout_wrapper)
        layout.addWidget(self._api_widget)
        
        self._on_source_changed(0)
        
        # Кнопки
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        
        self._import_btn = QPushButton("Импортировать")
        self._import_btn.clicked.connect(self.accept)
        
        self._cancel_btn = QPushButton("Отмена")
        self._cancel_btn.clicked.connect(self.reject)
        
        buttons_layout.addWidget(self._import_btn)
        buttons_layout.addWidget(self._cancel_btn)
        layout.addLayout(buttons_layout)
    
    def _on_source_changed(self, index: int):
        """Обработка смены источника"""
        self._file_path_widget.setVisible(index in [0, 1])
        self._file_path_edit.setVisible(index in [0, 1])
        self._file_path_btn.setVisible(index in [0, 1])
        
        self._api_widget.setVisible(index == 2)
        self._api_url_edit.setVisible(index == 2)
        self._api_key_edit.setVisible(index == 2)
    
    def _browse_file(self):
        """Выбор файла"""
        file_type = self._source_combo.currentIndex()
        if file_type == 0:  # JSON
            file_path, _ = QFileDialog.getOpenFileName(
                self, "Выберите JSON файл", filter="JSON (*.json)"
            )
        else:  # XML
            file_path, _ = QFileDialog.getOpenFileName(
                self, "Выберите XML файл", filter="XML (*.xml)"
            )
        
        if file_path:
            self._file_path_edit.setText(file_path)
    
    def get_imported_categories(self) -> List[Category]:
        """Получить импортированные категории"""
        # TODO: Реализовать импорт через парсер
        # Пока возвращаем пустой список
        from ....infra.parsers.polinom_mdm import PolinomMDMParser
        parser = PolinomMDMParser()
        
        source_type = self._source_combo.currentIndex()
        if source_type == 0:  # JSON
            json_path = self._file_path_edit.text()
            if json_path:
                return parser.parse_json(json_path)
        elif source_type == 1:  # XML
            xml_path = self._file_path_edit.text()
            if xml_path:
                return parser.parse_xml(xml_path)
        elif source_type == 2:  # API
            api_url = self._api_url_edit.text()
            api_key = self._api_key_edit.text()
            if api_url and api_key:
                return parser.fetch_from_api(api_url, api_key)
        
        return []
