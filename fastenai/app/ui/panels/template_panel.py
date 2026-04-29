from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ....app.services_container import ServiceContainer
from ....core.domain.models import Category, SessionState
from ....infra.parsers.polinom_mdm import PolinomMDMParser
from ..dialogs.add_category import AddCategoryDialog


class TemplateLoaderWorker(QThread):
    loaded = pyqtSignal(object)
    error = pyqtSignal(str)
    progress = pyqtSignal(int)

    def run(self) -> None:
        try:
            parser = PolinomMDMParser()
            self.progress.emit(20)
            if hasattr(parser, "fetch_templates"):
                templates = parser.fetch_templates()
            else:
                templates = []
            self.progress.emit(100)
            self.loaded.emit(templates or [])
        except Exception as exc:
            self.error.emit(str(exc))


class TemplatePanel(QWidget):
    """Панель управления категориями и шаблонами Polinom."""
    CLASS_NAME_RU = {"Bolt": "Болт", "Nut": "Гайка", "Washer": "Шайба"}

    categories_updated = pyqtSignal(object)

    def __init__(self, session: SessionState, services: ServiceContainer, parent=None) -> None:
        super().__init__(parent)
        self._session = session
        self._services = services
        self._templates: list[Category] = []
        self._loader: TemplateLoaderWorker | None = None
        self._progress_dialog: QProgressDialog | None = None
        self._build_ui()
        self._refresh_categories()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        left = QVBoxLayout()
        right = QVBoxLayout()

        left.addWidget(QLabel("Активные категории"))
        self.categories_list = QListWidget()
        self.add_manual_btn = QPushButton("Добавить вручную")
        self.remove_btn = QPushButton("Удалить выбранное")
        left.addWidget(self.categories_list, 1)
        left.addWidget(self.add_manual_btn)
        left.addWidget(self.remove_btn)

        right.addWidget(QLabel("Шаблоны Polinom:MDM"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Поиск шаблона")
        self.template_tree = QTreeWidget()
        self.template_tree.setHeaderLabels(["Шаблон", "Размеры"])
        self.load_btn = QPushButton("Загрузить из Polinom")
        self.import_btn = QPushButton("Импортировать выбранное")
        self.mdm_state = QLabel("MDM не подключен")
        right.addWidget(self.search_input)
        right.addWidget(self.template_tree, 1)
        right.addWidget(self.load_btn)
        right.addWidget(self.import_btn)
        right.addWidget(self.mdm_state)

        root.addLayout(left, 1)
        root.addLayout(right, 1)

        self.add_manual_btn.clicked.connect(self._add_manual)
        self.remove_btn.clicked.connect(self._remove_selected)
        self.load_btn.clicked.connect(self._load_templates)
        self.import_btn.clicked.connect(self._import_selected)
        self.search_input.textChanged.connect(self._filter_templates)

    def _refresh_categories(self) -> None:
        self.categories_list.clear()
        for category in self._session.categories:
            class_name = self.CLASS_NAME_RU.get(category.class_name, category.class_name)
            text = f"{category.name} | {class_name}"
            item = QListWidgetItem(text)
            item.setData(256, category.id)
            self.categories_list.addItem(item)

    def _add_manual(self) -> None:
        dialog = AddCategoryDialog(self)
        data = dialog.get_result()
        if not data:
            return
        category = Category.new(
            name=data["name"],
            class_name=data["class_name"],
            color_bgr=tuple(data["color_bgr"]),
            rule_id=data["rule_id"],
            rule_params=dict(data["rule_params"]),
        )
        self._session.categories.append(category)
        self._session.ensure_category(category)
        self._refresh_categories()
        self.categories_updated.emit(self._session.categories)

    def _remove_selected(self) -> None:
        item = self.categories_list.currentItem()
        if item is None:
            return
        category_id = item.data(256)
        self._session.categories = [c for c in self._session.categories if c.id != category_id]
        self._session.counters.pop(category_id, None)
        self._refresh_categories()
        self.categories_updated.emit(self._session.categories)

    def _load_templates(self) -> None:
        if self._loader is not None and self._loader.isRunning():
            return
        self._loader = TemplateLoaderWorker(self)
        self._loader.loaded.connect(self._on_templates_loaded)
        self._loader.error.connect(self._on_templates_error)
        self._loader.progress.connect(self._on_templates_progress)

        self._progress_dialog = QProgressDialog("Загрузка шаблонов...", "", 0, 100, self)
        self._progress_dialog.setCancelButton(None)
        self._progress_dialog.setWindowTitle("Загрузка Polinom")
        self._progress_dialog.show()
        self._loader.start()

    def _on_templates_progress(self, value: int) -> None:
        if self._progress_dialog is not None:
            self._progress_dialog.setValue(value)

    def _on_templates_loaded(self, templates: list[Category]) -> None:
        if self._progress_dialog is not None:
            self._progress_dialog.close()
        self._templates = templates
        self.template_tree.clear()
        if not templates:
            self.mdm_state.setText("MDM не подключен")
            return
        self.mdm_state.setText(f"Загружено шаблонов: {len(templates)}")
        groups: dict[str, QTreeWidgetItem] = {}
        for template in templates:
            class_name = self.CLASS_NAME_RU.get(template.class_name, template.class_name)
            parent = groups.get(class_name)
            if parent is None:
                parent = QTreeWidgetItem([class_name, ""])
                self.template_tree.addTopLevelItem(parent)
                groups[class_name] = parent
            dims = ", ".join(f"{k}={v}" for k, v in template.rule_params.items())
            child = QTreeWidgetItem([template.name, dims])
            child.setData(0, 256, template.id)
            parent.addChild(child)
        self.template_tree.expandAll()

    def _on_templates_error(self, message: str) -> None:
        if self._progress_dialog is not None:
            self._progress_dialog.close()
        self.mdm_state.setText("MDM не подключен")
        QMessageBox.warning(self, "Загрузка шаблонов", message)

    def _import_selected(self) -> None:
        item = self.template_tree.currentItem()
        if item is None or item.parent() is None:
            return
        template_name = item.text(0)
        category = next((tpl for tpl in self._templates if tpl.name == template_name), None)
        if category is None:
            return
        self._session.categories.append(category)
        self._session.ensure_category(category)
        self._refresh_categories()
        self.categories_updated.emit(self._session.categories)

    def _filter_templates(self, query: str) -> None:
        query = query.strip().lower()
        for i in range(self.template_tree.topLevelItemCount()):
            top = self.template_tree.topLevelItem(i)
            visible_children = 0
            for j in range(top.childCount()):
                child = top.child(j)
                match = query in child.text(0).lower() or query in child.text(1).lower()
                child.setHidden(not match)
                if match:
                    visible_children += 1
            top.setHidden(visible_children == 0 and bool(query))
