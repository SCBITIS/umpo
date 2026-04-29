from __future__ import annotations

import os
from typing import List, Optional
import cv2

from PyQt5.QtCore import Qt, pyqtSlot, QMetaObject, Q_ARG
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QSplitter, QVBoxLayout, QHBoxLayout,
    QAction, QToolBar, QFileDialog, QMessageBox, QLabel, QPushButton,
    QDoubleSpinBox, QStatusBar
)

from ..config.settings import AppSettings
from ..core.domain.models import Category, FrameResult, SessionState
from ..core.services.detect_service import DetectService
from ..core.services.measure_service import MeasureService
from ..core.services.categorize_service import CategorizeService
from ..core.services.commit_service import CommitService
from ..core.services.overlay_service import OverlayService
from ..infra.sources.image_sequence import ImageSequenceSource
from ..app.widgets import ImageView, CategoriesTable
from ..app.dialogs import AddCategoryDialog
from ..app.worker import FrameProcessorWorker, FrameProcessorThread, ProcessRequest


class MainWindow(QMainWindow):
    def __init__(
        self,
        settings: AppSettings,
        state: SessionState,
        source: ImageSequenceSource,
        detect_service: DetectService,
        measure_service: MeasureService,
        categorize_service: CategorizeService,
        commit_service: CommitService,
        overlay_service: OverlayService,
    ):
        super().__init__()
        self.setWindowTitle("FastenAI (Режим изображений)")

        self._settings = settings
        self._state = state
        self._source = source
        self._detect = detect_service
        self._measure = measure_service
        self._categorize = categorize_service
        self._commit = commit_service
        self._overlay = overlay_service

        self._last_frame: Optional[FrameResult] = None
        self._last_image_bgr = None

        self._request_seq = 0
        self._active_request_id = -1

        self._build_ui()
        self._setup_worker()

        self._refresh_categories_table()
        self._update_status()

    # ---------------- UI ----------------

    def _build_ui(self):
        self.setStatusBar(QStatusBar(self))

        self.toolbar = QToolBar("Основная")
        self.toolbar.setMovable(False)
        self.addToolBar(self.toolbar)

        # Actions (Open/Navigation)
        self.act_open_folder = QAction("Открыть папку", self)
        self.act_open_folder.triggered.connect(self.on_open_folder)
        self.toolbar.addAction(self.act_open_folder)

        self.act_open_files = QAction("Открыть файлы", self)
        self.act_open_files.triggered.connect(self.on_open_files)
        self.toolbar.addAction(self.act_open_files)

        self.toolbar.addSeparator()

        self.act_prev = QAction("Предыдущее", self)
        self.act_prev.triggered.connect(self.on_prev)
        self.toolbar.addAction(self.act_prev)

        self.act_next = QAction("Следующее", self)
        self.act_next.triggered.connect(self.on_next)
        self.toolbar.addAction(self.act_next)

        self.toolbar.addSeparator()

        # Categories actions
        self.act_add_cat = QAction("Добавить категорию", self)
        self.act_add_cat.triggered.connect(self.on_add_category)
        self.toolbar.addAction(self.act_add_cat)

        self.act_remove_cat = QAction("Удалить категорию", self)
        self.act_remove_cat.triggered.connect(self.on_remove_category)
        self.toolbar.addAction(self.act_remove_cat)

        self.toolbar.addSeparator()

        # Commit actions
        self.act_fix_selected = QAction("Закрепить выбранное", self)
        self.act_fix_selected.triggered.connect(self.on_fix_selected)
        self.toolbar.addAction(self.act_fix_selected)

        self.act_fix_all = QAction("Закрепить всё", self)
        self.act_fix_all.triggered.connect(self.on_fix_all)
        self.toolbar.addAction(self.act_fix_all)

        self.act_undo = QAction("Отменить", self)
        self.act_undo.triggered.connect(self.on_undo)
        self.toolbar.addAction(self.act_undo)

        self.toolbar.addSeparator()

        # Pixel ratio
        self.pixel_spin = QDoubleSpinBox()
        self.pixel_spin.setRange(0.0001, 10.0)
        self.pixel_spin.setDecimals(6)
        self.pixel_spin.setValue(self._state.pixel_ratio_mm_per_px)
        self.pixel_spin.setSingleStep(0.001)
        self.pixel_spin.valueChanged.connect(self.on_pixel_ratio_changed)
        self.toolbar.addWidget(QLabel("  мм/пикс: "))
        self.toolbar.addWidget(self.pixel_spin)

        # Central
        central = QWidget()
        self.setCentralWidget(central)
        main = QHBoxLayout(central)

        splitter = QSplitter(Qt.Horizontal)
        main.addWidget(splitter)

        self.image_view = ImageView()
        self.image_view.dropped_paths.connect(self.on_dropped_paths)
        splitter.addWidget(self.image_view)

        right = QWidget()
        right_lay = QVBoxLayout(right)

        self.info_label = QLabel("Перетащите изображения/папку или используйте Открыть.")
        self.info_label.setWordWrap(True)
        right_lay.addWidget(self.info_label)

        self.cat_table = CategoriesTable()
        right_lay.addWidget(self.cat_table, stretch=1)

        # quick buttons (то, что не в тулбар идейно)
        btn_row = QHBoxLayout()
        self.btn_fix_selected = QPushButton("Закрепить выбранное")
        self.btn_fix_selected.clicked.connect(self.on_fix_selected)
        self.btn_fix_all = QPushButton("Закрепить всё")
        self.btn_fix_all.clicked.connect(self.on_fix_all)
        btn_row.addWidget(self.btn_fix_selected)
        btn_row.addWidget(self.btn_fix_all)
        right_lay.addLayout(btn_row)

        self.uncat_label = QLabel("Без категории (красным): 0")
        right_lay.addWidget(self.uncat_label)

        splitter.addWidget(right)
        splitter.setSizes([900, 400])

    # ---------------- Worker thread ----------------

    def _setup_worker(self):
        self._worker = FrameProcessorWorker(self._detect, self._measure, self._categorize, self._state)
        self._thread = FrameProcessorThread(self._worker)
        self._worker.moveToThread(self._thread)

        self._worker.finished.connect(self._on_processed)
        self._worker.failed.connect(self._on_failed)

        self._thread.start()

    def _enqueue_process_current(self):
        p = self._source.current_path()
        if not p:
            return
        self._request_seq += 1
        rid = self._request_seq
        self._active_request_id = rid
        req = ProcessRequest(request_id=rid, image_path=p)

        # invoke worker.process(req) in worker thread
        QMetaObject.invokeMethod(
            self._worker,
            "process",
            Qt.QueuedConnection,
            Q_ARG(object, req)
        )

        self.statusBar().showMessage(f"Обработка: {os.path.basename(p)} ...")

    @pyqtSlot(int, object, object)
    def _on_processed(self, request_id: int, frame: FrameResult, image_bgr):
        if request_id != self._active_request_id:
            return  # устаревший результат
        self._last_frame = frame
        self._last_image_bgr = image_bgr

        rendered = self._overlay.render(image_bgr, frame, self._state.categories)
        self.image_view.set_image_bgr(rendered)

        self._refresh_categories_table(frame.live_counts)
        self.uncat_label.setText(f"Без категории (красным): {frame.uncategorized_count}")
        self._update_status()

        self.statusBar().showMessage(f"Готово: {os.path.basename(frame.image_path)}", 3000)

    @pyqtSlot(int, str)
    def _on_failed(self, request_id: int, err: str):
        if request_id != self._active_request_id:
            return
        QMessageBox.critical(self, "Ошибка обработки", err)
        self.statusBar().showMessage("Ошибка", 3000)

    # ---------------- Actions ----------------

    def on_open_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Открыть папку")
        if not folder:
            return
        paths = ImageSequenceSource.list_images_in_folder(folder)
        self._source.set_items(paths)
        self._enqueue_process_current()

    def on_open_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Открыть изображения", filter="Изображения (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp)")
        if not files:
            return
        self._source.set_items(files)
        self._enqueue_process_current()

    def on_dropped_paths(self, paths: List[str]):
        # если бросили папку — добавим все картинки из нее
        files: List[str] = []
        for p in paths:
            if os.path.isdir(p):
                files.extend(ImageSequenceSource.list_images_in_folder(p))
            elif os.path.isfile(p):
                files.append(p)

        if not files:
            return

        # если уже есть список — добавим, иначе set
        if self._source.count() == 0:
            self._source.set_items(files)
        else:
            self._source.add_items(files)

        self._enqueue_process_current()

    def on_prev(self):
        self._source.prev()
        self._enqueue_process_current()

    def on_next(self):
        self._source.next()
        self._enqueue_process_current()

    def on_add_category(self):
        dlg = AddCategoryDialog(self)
        data = dlg.get_result()
        if not data:
            return

        cat = Category.new(
            name=data["name"],
            class_name=data["class_name"],
            color_bgr=tuple(data["color_bgr"]),
            rule_id=data["rule_id"],
            rule_params=dict(data["rule_params"])
        )
        self._state.categories.append(cat)
        self._state.ensure_category(cat)

        # пересчитаем текущий кадр (без повторной детекции не получится — категории влияют только на категоризацию,
        # но категоризация зависит от measurements; они уже есть, однако worker заново сделает pipeline — так проще и стабильнее)
        self._enqueue_process_current()

    def on_remove_category(self):
        cid = self.cat_table.selected_category_id()
        if not cid:
            QMessageBox.information(self, "Удалить категорию", "Сначала выберите строку категории.")
            return
        self._state.categories = [c for c in self._state.categories if c.id != cid]
        self._state.counters.pop(cid, None)
        self._enqueue_process_current()

    def on_fix_all(self):
        if not self._last_frame:
            return
        if self._commit.needs_warning_for_image(self._last_frame.image_path):
            ok = QMessageBox.question(
                self,
                "Предупреждение",
                "Это изображение уже было закреплено ранее. Закрепить снова?",
                QMessageBox.Yes | QMessageBox.No
            )
            if ok != QMessageBox.Yes:
                return

        self._commit.commit_all(self._last_frame)
        self._refresh_categories_table(self._last_frame.live_counts)
        self._update_status()

    def on_fix_selected(self):
        if not self._last_frame:
            return
        cid = self.cat_table.selected_category_id()
        if not cid:
            QMessageBox.information(self, "Закрепить выбранное", "Сначала выберите строку категории.")
            return

        if self._commit.needs_warning_for_image(self._last_frame.image_path):
            ok = QMessageBox.question(
                self,
                "Предупреждение",
                "Это изображение уже было закреплено ранее. Закрепить снова?",
                QMessageBox.Yes | QMessageBox.No
            )
            if ok != QMessageBox.Yes:
                return

        self._commit.commit_selected(self._last_frame, cid)
        self._refresh_categories_table(self._last_frame.live_counts)
        self._update_status()

    def on_undo(self):
        rec = self._commit.undo_last()
        if rec is None:
            QMessageBox.information(self, "Отменить", "Нет закреплений для отмены.")
            return
        # totals изменились; live_counts не менялись
        live = self._last_frame.live_counts if self._last_frame else None
        self._refresh_categories_table(live)
        self._update_status()

    def on_pixel_ratio_changed(self, v: float):
        self._state.pixel_ratio_mm_per_px = float(v)
        self._measure.set_pixel_ratio(float(v))
        # пересчитать текущий кадр (measurement влияет на категоризацию)
        self._enqueue_process_current()

    # ---------------- Helpers ----------------

    def _refresh_categories_table(self, live_counts: Optional[dict] = None):
        self.cat_table.render(self._state, live_counts=live_counts)

    def _update_status(self):
        p = self._source.current_path()
        idx = self._source.current_index()
        n = self._source.count()
        if p:
            self.info_label.setText(f"Изображение: {os.path.basename(p)} ({idx+1}/{n}) | Категории: {len(self._state.categories)} | Соотношение пикселей: {self._state.pixel_ratio_mm_per_px}")
        else:
            self.info_label.setText("Изображения не загружены. Используйте Открыть папку/файлы или Перетащить.")
