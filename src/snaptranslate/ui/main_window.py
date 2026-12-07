"""Main SnapTranslate window: screenshot OCR, offline translation, and settings."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QSettings, QStandardPaths, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from snaptranslate.core.capture.screen_capture import capture_region
from snaptranslate.core.ocr.paddle_ocr_engine import PaddleOCREngine
from snaptranslate.core.translation.argos_engine import LANGUAGES
from snaptranslate.core.translation.model_based_engine import ModelBasedTranslationEngine
from snaptranslate.ui.global_hotkey import GlobalHotkey
from snaptranslate.ui.branding import StartupLogo, create_app_icon
from snaptranslate.ui.screenshot_overlay import ScreenshotOverlay
from snaptranslate.ui.translation_worker import (
    ModelManagementWorker,
    OCRPreloadWorker,
    ScreenshotTranslationWorker,
    TextTranslationWorker,
    TranslationPreloadWorker,
)


class MainWindow(QMainWindow):
    """SnapTranslate desktop shell and offline translation workflow."""

    startup_progress = Signal(str)
    startup_finished = Signal()

    def __init__(self, auto_startup: bool = True) -> None:
        super().__init__()
        self.setWindowTitle("SnapTranslate")
        self.setWindowIcon(create_app_icon())
        self.resize(1180, 760)
        self.setMinimumSize(900, 620)

        self.settings = QSettings("SnapTranslate", "SnapTranslate")
        self.ocr_engine = PaddleOCREngine()
        app_data = Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation
        ))
        self.translation_model_root = app_data / "models" / "translation"
        self.translation_catalog_path = Path(__file__).resolve().parents[3] / "models" / "translation_catalog.json"
        self.translation_engine = ModelBasedTranslationEngine(
            self.translation_model_root,
            self.translation_catalog_path,
            str(self.settings.value("translation/model_id", "m2m100-418m-int8")),
        )
        self._downloadable_model_ids: set[str] = set()
        self._installed_model_ids: set[str] = set()
        self._protected_model_ids: set[str] = set()
        self._model_catalog_loaded = False
        self._overlay: ScreenshotOverlay | None = None
        self._hotkey: GlobalHotkey | None = None
        self._worker_thread: QThread | None = None
        self._ocr_preload_thread: QThread | None = None
        self._ocr_preload_worker: OCRPreloadWorker | None = None
        self._ocr_preloading = False
        self._ocr_preload_ready = False
        self._translation_preload_thread: QThread | None = None
        self._translation_preload_worker: TranslationPreloadWorker | None = None
        self._startup_pending = False
        self._worker: ScreenshotTranslationWorker | TextTranslationWorker | None = None
        self._model_thread: QThread | None = None
        self._model_worker: ModelManagementWorker | None = None
        self._active_text_output: QPlainTextEdit | None = None
        self._active_text_status: QLabel | None = None
        self._active_task: dict[str, str] | None = None
        # Session-only records: deliberately never written to QSettings or disk.
        self._recent_tasks: list[dict[str, str]] = []
        self._temporary_image: Path | None = None

        self.pages = QStackedWidget()
        self._nav_buttons: list[QPushButton] = []
        self.pages.addWidget(self._build_capture_page())
        self.pages.addWidget(self._build_text_page())
        self.pages.addWidget(self._build_history_page())
        self.pages.addWidget(self._build_settings_page())

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(204)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 24, 18, 18)
        side.setSpacing(8)

        brand_row = QWidget()
        brand_layout = QHBoxLayout(brand_row)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(9)
        brand_layout.addWidget(StartupLogo(size=(34, 28)))
        brand = QLabel("SnapTranslate")
        brand.setObjectName("brand")
        brand_layout.addWidget(brand)
        brand_layout.addStretch()
        side.addWidget(brand_row)
        tagline = QLabel("OFFLINE TRANSLATOR")
        tagline.setObjectName("tagline")
        side.addWidget(tagline)
        side.addSpacing(28)

        for index, title in enumerate(("截图翻译", "文本翻译", "历史记录", "设置")):
            button = QPushButton(title)
            button.setObjectName("navButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setCheckable(True)
            button.clicked.connect(
                lambda checked=False, selected=index: self._select_navigation(selected)
            )
            side.addWidget(button)
            self._nav_buttons.append(button)
        self._nav_buttons[0].setChecked(True)
        side.addStretch()

        local_badge = QLabel("●  本地处理 · 不上传")
        local_badge.setObjectName("localBadge")
        side.addWidget(local_badge)

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(sidebar)
        root.addWidget(self.pages, 1)
        self.setCentralWidget(central)
        self.setStyleSheet(self._stylesheet())
        self.statusBar().showMessage("就绪 · 截图和翻译均在本机处理")
        self._register_global_hotkey(self._saved_hotkey())
        self._refresh_translation_status()
        if auto_startup:
            self.begin_startup()

    @staticmethod
    def _stylesheet() -> str:
        return """
        QMainWindow, QWidget { background: #f5f7fb; color: #202938; font-family: "Microsoft YaHei UI"; font-size: 10pt; }
        #sidebar { background: #ffffff; border-right: 1px solid #e7ebf2; }
        #brand { color: #17243a; font-size: 21pt; font-weight: 700; }
        #tagline { color: #8b96a8; font-size: 8pt; letter-spacing: 1px; }
        #navButton { text-align: left; padding: 12px 14px; border: 0; border-radius: 9px; color: #667085; background: transparent; }
        #navButton:hover { background: #f3f6fb; color: #243b60; }
        #navButton:checked { background: #eaf1ff; color: #285fbd; font-weight: 600; }
        #localBadge { color: #24845a; background: #eaf7f0; border-radius: 8px; padding: 9px; font-size: 8pt; }
        #pageTitle { font-size: 23pt; font-weight: 700; color: #17243a; }
        #subtitle { color: #7c8798; }
        #panel { background: #ffffff; border: 1px solid #e7ebf2; border-radius: 12px; }
        #panelTitle { font-size: 10pt; font-weight: 600; color: #344054; }
        #muted { color: #8993a3; font-size: 9pt; }
        QPlainTextEdit { background: #fbfcfe; border: 1px solid #e6eaf0; border-radius: 8px; padding: 12px; selection-background-color: #cfe0ff; }
        QComboBox, QLineEdit { background: #ffffff; border: 1px solid #dfe5ee; border-radius: 7px; padding: 8px 10px; min-height: 20px; }
        QPushButton { background: #ffffff; border: 1px solid #dfe5ee; border-radius: 8px; padding: 9px 14px; }
        QPushButton:hover { background: #f1f5fb; }
        #primaryButton { background: #326bd1; color: white; border: 0; font-weight: 600; padding: 11px 18px; }
        #primaryButton:hover { background: #285bb6; }
        #statusHint { color: #718096; padding: 5px 2px; }
        """

    def _panel(self, title: str, subtitle: str = "") -> tuple[QFrame, QVBoxLayout]:
        panel = QFrame()
        panel.setObjectName("panel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("panelTitle")
        layout.addWidget(heading)
        if subtitle:
            detail = QLabel(subtitle)
            detail.setObjectName("muted")
            layout.addWidget(detail)
        return panel, layout

    def _page_header(self, title: str, subtitle: str) -> QVBoxLayout:
        layout = QVBoxLayout()
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        detail = QLabel(subtitle)
        detail.setObjectName("subtitle")
        layout.addWidget(heading)
        layout.addWidget(detail)
        return layout

    def _language_selector(self, default: str, include_auto: bool = True) -> QComboBox:
        combo = QComboBox()
        for label, code in LANGUAGES.items():
            if code == "auto" and not include_auto:
                continue
            combo.addItem(label, code)
        combo.setCurrentIndex(max(0, combo.findData(default)))
        return combo

    def _target_language_selector(self, default: str = "en") -> QComboBox:
        combo = QComboBox()
        for label, code in LANGUAGES.items():
            if code != "auto":
                combo.addItem(label, code)
        combo.setCurrentIndex(max(0, combo.findData(default)))
        return combo

    def _build_capture_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 22)
        layout.setSpacing(16)
        layout.addLayout(self._page_header(
            "截图翻译", "框选屏幕内容，自动识别文字并使用本地模型翻译。"
        ))

        toolbar = QHBoxLayout()
        self.capture_button = QPushButton("⌗  开始截图  ·  Ctrl+Shift+S")
        self.capture_button.setObjectName("primaryButton")
        self.capture_button.clicked.connect(self.start_screenshot)
        toolbar.addWidget(self.capture_button)
        toolbar.addStretch()
        toolbar.addWidget(QLabel("原文语言"))
        self.capture_source = self._language_selector("auto")
        toolbar.addWidget(self.capture_source)
        arrow = QLabel("→")
        toolbar.addWidget(arrow)
        toolbar.addWidget(QLabel("翻译为"))
        self.capture_target = self._target_language_selector()
        toolbar.addWidget(self.capture_target)
        layout.addLayout(toolbar)

        panes = QHBoxLayout()
        panes.setSpacing(14)
        original_panel, original_layout = self._panel("识别原文", "OCR 结果 · 可编辑")
        self.ocr_output = QPlainTextEdit()
        self.ocr_output.setPlaceholderText("截图后，识别出的文字会显示在这里。")
        original_layout.addWidget(self.ocr_output, 1)
        original_actions = QHBoxLayout()
        copy_original = QPushButton("复制原文")
        copy_original.clicked.connect(lambda: self._copy(self.ocr_output))
        original_actions.addStretch()
        original_actions.addWidget(copy_original)
        original_layout.addLayout(original_actions)

        translated_panel, translated_layout = self._panel("翻译结果", "离线翻译 · 不需要联网")
        self.translation_output = QPlainTextEdit()
        self.translation_output.setPlaceholderText("翻译结果会显示在这里。")
        translated_layout.addWidget(self.translation_output, 1)
        translated_actions = QHBoxLayout()
        self.translation_hint = QLabel("等待截图")
        self.translation_hint.setObjectName("muted")
        copy_translation = QPushButton("复制译文")
        copy_translation.clicked.connect(lambda: self._copy(self.translation_output))
        translated_actions.addWidget(self.translation_hint, 1)
        translated_actions.addWidget(copy_translation)
        translated_layout.addLayout(translated_actions)
        panes.addWidget(original_panel, 1)
        panes.addWidget(translated_panel, 1)
        layout.addLayout(panes, 1)

        bottom = QHBoxLayout()
        self.workflow_status = QLabel("准备就绪 · 首次运行会初始化 OCR 模型")
        self.workflow_status.setObjectName("statusHint")
        bottom.addWidget(self.workflow_status, 1)
        self.translate_again_button = QPushButton("重新翻译")
        self.translate_again_button.clicked.connect(self._translate_current_ocr)
        bottom.addWidget(self.translate_again_button)
        layout.addLayout(bottom)
        return page

    def _build_text_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 22)
        layout.setSpacing(16)
        layout.addLayout(self._page_header("文本翻译", "支持 100 种语言；自动识别中文、English、日本語，其他语言请手动选择源语言。"))
        language_row = QHBoxLayout()
        language_row.addWidget(QLabel("源语言"))
        self.text_source = self._language_selector("auto")
        language_row.addWidget(self.text_source)
        language_row.addWidget(QLabel("目标语言"))
        self.text_target = self._target_language_selector()
        language_row.addWidget(self.text_target)
        language_row.addStretch()
        layout.addLayout(language_row)

        source_panel, source_layout = self._panel("输入文本")
        self.text_input = QPlainTextEdit()
        self.text_input.setPlaceholderText("在这里输入或粘贴需要翻译的内容……")
        source_layout.addWidget(self.text_input, 1)
        target_panel, target_layout = self._panel("翻译结果")
        self.text_translation_output = QPlainTextEdit()
        self.text_translation_output.setReadOnly(True)
        self.text_translation_output.setPlaceholderText("翻译结果会显示在这里。")
        target_layout.addWidget(self.text_translation_output, 1)
        layout.addWidget(source_panel, 1)
        layout.addWidget(target_panel, 1)

        actions = QHBoxLayout()
        self.text_translate_button = QPushButton("开始翻译")
        self.text_translate_button.setObjectName("primaryButton")
        self.text_translate_button.clicked.connect(self._translate_text)
        actions.addWidget(self.text_translate_button)
        self.text_translation_status = QLabel("自动识别中 / 英 / 日 · 其他语言可手动选择")
        self.text_translation_status.setObjectName("muted")
        actions.addWidget(self.text_translation_status, 1)
        copy = QPushButton("复制译文")
        copy.clicked.connect(lambda: self._copy(self.text_translation_output))
        actions.addWidget(copy)
        layout.addLayout(actions)
        return page

    def _build_history_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 22)
        layout.setSpacing(16)
        layout.addLayout(self._page_header(
            "历史记录", "仅显示当前程序运行期间的任务，关闭程序后自动清空。"
        ))
        panel, panel_layout = self._panel("最近任务")
        self.recent_tasks_empty = QLabel("本次会话还没有完成的翻译任务。")
        self.recent_tasks_empty.setObjectName("muted")
        self.recent_tasks_empty.setWordWrap(True)
        panel_layout.addWidget(self.recent_tasks_empty)
        self.recent_tasks_list = QListWidget()
        self.recent_tasks_list.currentItemChanged.connect(
            self._show_recent_task_detail
        )
        self.recent_tasks_list.hide()
        panel_layout.addWidget(self.recent_tasks_list, 1)
        self.recent_task_detail = QPlainTextEdit()
        self.recent_task_detail.setReadOnly(True)
        self.recent_task_detail.setPlaceholderText("选择一条最近任务，查看原文和译文。")
        self.recent_task_detail.setMinimumHeight(180)
        panel_layout.addWidget(self.recent_task_detail)
        layout.addWidget(panel, 1)
        return page

    @staticmethod
    def _language_name(code: str) -> str:
        if code == "auto":
            return "自动识别"
        return next((name for name, value in LANGUAGES.items() if value == code), code)

    def _record_recent_task(
        self, task_type: str, source: str, target: str,
        original: str, translated: str,
    ) -> None:
        original = original.strip()
        translated = translated.strip()
        if not original or not translated:
            return
        task = {
            "type": task_type,
            "time": datetime.now().strftime("%H:%M:%S"),
            "source": self._language_name(source),
            "target": self._language_name(target),
            "original": original,
            "translated": translated,
        }
        self._recent_tasks.insert(0, task)
        self.recent_tasks_empty.hide()
        self.recent_tasks_list.show()
        preview = " ".join(original.split())
        if len(preview) > 56:
            preview = preview[:56] + "…"
        item = QListWidgetItem(
            f"{task_type}  ·  {task['time']}  ·  {task['source']} → {task['target']}\n{preview}"
        )
        item.setData(Qt.ItemDataRole.UserRole, task)
        self.recent_tasks_list.insertItem(0, item)
        self.recent_tasks_list.setCurrentItem(item)

    def _show_recent_task_detail(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None = None
    ) -> None:
        if current is None:
            self.recent_task_detail.clear()
            return
        task = current.data(Qt.ItemDataRole.UserRole)
        if not isinstance(task, dict):
            return
        self.recent_task_detail.setPlainText(
            f"任务类型：{task['type']}\n"
            f"时间：{task['time']}\n"
            f"语言：{task['source']} → {task['target']}\n\n"
            f"原文\n{task['original']}\n\n"
            f"译文\n{task['translated']}"
        )

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 22)
        layout.setSpacing(16)
        layout.addLayout(self._page_header("设置", "管理快捷键与本地模型状态。"))

        hotkey_panel, hotkey_layout = self._panel("全局截图快捷键")
        hint = QLabel("即使软件在后台运行，也可以使用快捷键快速框选屏幕。")
        hint.setObjectName("muted")
        self.hotkey_input = QLineEdit(self._saved_hotkey())
        self.hotkey_input.setMaximumWidth(280)
        save_button = QPushButton("保存快捷键")
        save_button.clicked.connect(self.save_hotkey)
        hotkey_row = QHBoxLayout()
        hotkey_row.addWidget(self.hotkey_input)
        hotkey_row.addWidget(save_button)
        hotkey_row.addStretch()
        hotkey_layout.addWidget(hint)
        hotkey_layout.addLayout(hotkey_row)
        layout.addWidget(hotkey_panel)

        model_panel, model_layout = self._panel("本地模型")
        self.ocr_model_status = QLabel("OCR：按需加载，首次识别需要初始化模型")
        self.translation_model_status = QLabel("翻译：检查中…")
        self.ocr_model_status.setObjectName("muted")
        self.translation_model_status.setObjectName("muted")
        model_layout.addWidget(self.translation_model_status)

        self.model_direction_combo = QComboBox()
        self.model_direction_combo.setPlaceholderText("正在读取本地模型…")
        self.model_direction_combo.currentIndexChanged.connect(
            self._update_model_install_button
        )
        model_actions = QHBoxLayout()
        self.model_install_button = QPushButton("下载所选模型")
        self.model_install_button.setObjectName("primaryButton")
        self.model_install_button.setEnabled(False)
        self.model_install_button.clicked.connect(
            lambda: self._start_model_management("install")
        )
        self.model_import_button = QPushButton("导入 ZIP")
        self.model_import_button.clicked.connect(self._choose_model_archive)
        self.model_import_button.setEnabled(False)
        self.model_activate_button = QPushButton("设为当前模型")
        self.model_activate_button.clicked.connect(self._activate_selected_model)
        self.model_activate_button.setEnabled(False)
        self.model_remove_button = QPushButton("卸载模型")
        self.model_remove_button.clicked.connect(self._remove_selected_model)
        self.model_remove_button.setEnabled(False)
        model_actions.addWidget(self.model_direction_combo, 1)
        model_actions.addWidget(self.model_install_button)
        model_actions.addWidget(self.model_import_button)
        model_actions.addWidget(self.model_activate_button)
        model_actions.addWidget(self.model_remove_button)
        model_layout.addLayout(model_actions)
        self.model_active_status = QLabel("当前翻译模型：检查中…")
        self.model_active_status.setObjectName("muted")
        model_layout.addWidget(self.model_active_status)
        self.model_catalog_status = QLabel("进入设置时自动读取模型状态。未安装的模型可导入匹配的 ZIP。")
        self.model_catalog_status.setWordWrap(True)
        self.model_catalog_status.setObjectName("muted")
        model_layout.addWidget(self.model_catalog_status)
        layout.addWidget(model_panel)
        layout.addStretch()
        return page

    def _choose_model_archive(self) -> None:
        model_id = str(self.model_direction_combo.currentData() or "")
        if not model_id:
            return
        archive, _ = QFileDialog.getOpenFileName(
            self, "选择 SnapTranslate 模型 ZIP", "", "模型压缩包 (*.zip)"
        )
        if archive:
            self._start_model_management("import", Path(archive))

    def _remove_selected_model(self) -> None:
        model_id = str(self.model_direction_combo.currentData() or "")
        if not model_id or model_id in self._protected_model_ids:
            return
        label = self.model_direction_combo.currentText()
        answer = QMessageBox.question(
            self,
            "确认卸载模型",
            f"确定卸载 {label}？\n卸载后需要重新导入或下载才能使用。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._start_model_management("remove")

    def _start_model_management(
        self, action: str, archive_path: Path | None = None
    ) -> None:
        if self._model_thread is not None and self._model_thread.isRunning():
            return
        model_id = ""
        if action in ("install", "import", "remove"):
            model_id = str(self.model_direction_combo.currentData() or "")
            if not model_id:
                return
        self.model_install_button.setEnabled(False)
        self.model_import_button.setEnabled(False)
        self.model_remove_button.setEnabled(False)
        self.model_activate_button.setEnabled(False)
        self.model_catalog_status.setText(
            "正在检查本地模型…" if action == "refresh"
            else "正在验证并导入模型 ZIP…" if action == "import"
            else "正在卸载模型…" if action == "remove"
            else "正在下载并安装模型…"
        )
        thread = QThread(self)
        worker = ModelManagementWorker(action, model_id, archive_path)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self.model_catalog_status.setText)
        worker.catalog_ready.connect(self._update_model_catalog)
        worker.failed.connect(self._on_model_management_failed)
        worker.failed.connect(thread.quit)
        worker.catalog_ready.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_model_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._model_thread = thread
        self._model_worker = worker
        thread.start()

    def _update_model_catalog(self, rows: list) -> None:
        installed = []
        downloadable = []
        self._downloadable_model_ids.clear()
        self._installed_model_ids.clear()
        self._protected_model_ids.clear()
        previous_id = str(
            self.model_direction_combo.currentData()
            or self.translation_engine.selected_model_id
        )
        self.model_direction_combo.blockSignals(True)
        self.model_direction_combo.clear()
        for model_id, label, status, is_default, _runtime in rows:
            is_installed = status == "已安装"
            display_label = f"{label}（{'已安装' if is_installed else '未安装'}）"
            if is_default:
                display_label += " · 不可卸载"
                self._protected_model_ids.add(model_id)
            self.model_direction_combo.addItem(display_label, model_id)
            if status == "已安装":
                installed.append(label)
                self._installed_model_ids.add(model_id)
            elif status == "可下载":
                downloadable.append(label)
                self._downloadable_model_ids.add(model_id)
        restore_index = self.model_direction_combo.findData(previous_id)
        if restore_index >= 0:
            self.model_direction_combo.setCurrentIndex(restore_index)
        self.model_direction_combo.blockSignals(False)
        self._update_model_install_button()
        self._model_catalog_loaded = True
        self.model_catalog_status.setText(
            f"已安装 {len(installed)} 个模型 · 未安装 {self.model_direction_combo.count() - len(installed)} 个模型。"
            "未安装模型可导入对应 ZIP；下载功能仅对已发布安装包的模型开放。"
        )
        self._refresh_translation_status()

    def _update_model_install_button(self, *_args) -> None:
        model_id = str(self.model_direction_combo.currentData() or "")
        is_installed = model_id in self._installed_model_ids
        can_download = bool(model_id) and model_id in self._downloadable_model_ids and not is_installed
        can_import = bool(model_id) and not is_installed
        can_activate = is_installed and model_id != self.translation_engine.selected_model_id
        can_remove = is_installed and model_id not in self._protected_model_ids

        self.model_install_button.setVisible(can_download)
        self.model_install_button.setEnabled(can_download)
        self.model_import_button.setVisible(can_import)
        self.model_import_button.setEnabled(can_import)
        self.model_activate_button.setVisible(can_activate)
        self.model_activate_button.setEnabled(can_activate)
        self.model_remove_button.setVisible(can_remove)
        self.model_remove_button.setEnabled(can_remove)

    def _activate_selected_model(self) -> None:
        model_id = str(self.model_direction_combo.currentData() or "")
        if not model_id or model_id not in self._installed_model_ids:
            return
        try:
            self.translation_engine.set_model_id(model_id)
        except (RuntimeError, ValueError) as exc:
            QMessageBox.warning(self, "切换模型失败", str(exc))
            return
        self.settings.setValue("translation/model_id", model_id)
        self.settings.sync()
        self._refresh_translation_status()
        self._update_model_install_button()
        self.statusBar().showMessage("已切换当前翻译模型", 4000)

    def _on_model_management_failed(self, message: str) -> None:
        self.model_catalog_status.setText(f"模型操作失败：{message}")
        self.statusBar().showMessage(f"模型操作失败：{message}", 10000)

    def _on_model_thread_finished(self) -> None:
        self._update_model_install_button()
        self._model_thread = None
        self._model_worker = None

    def _saved_hotkey(self) -> str:
        return str(self.settings.value("shortcuts/screenshot", "Ctrl+Shift+S"))

    def _register_global_hotkey(self, shortcut: str) -> None:
        try:
            hotkey = GlobalHotkey(shortcut)
            hotkey.activated.connect(self.start_screenshot)
            self._hotkey = hotkey
        except (RuntimeError, ValueError, OSError) as exc:
            self._hotkey = None
            self.statusBar().showMessage(f"全局快捷键不可用：{exc}", 10000)

    def save_hotkey(self) -> None:
        shortcut = self.hotkey_input.text().strip()
        old_hotkey = self._hotkey
        try:
            candidate = GlobalHotkey(shortcut)
        except (RuntimeError, ValueError, OSError) as exc:
            QMessageBox.warning(self, "快捷键设置失败", str(exc))
            return
        candidate.activated.connect(self.start_screenshot)
        self._hotkey = candidate
        self.settings.setValue("shortcuts/screenshot", shortcut)
        self.settings.sync()
        if old_hotkey is not None:
            old_hotkey.close()
        self.statusBar().showMessage(f"已保存全局截图快捷键：{shortcut}", 5000)

    def begin_startup(self) -> None:
        """Run OCR and translation initialization sequentially in background threads."""
        if self._startup_pending:
            return
        self._startup_pending = True
        self.startup_progress.emit("正在初始化 OCR 识别引擎…")
        self.workflow_status.setText("正在初始化 OCR 识别引擎…")
        self._start_ocr_preload()

    def _start_ocr_preload(self) -> None:
        """Initialize PaddleOCR in the background after the UI is ready."""
        if self._ocr_preload_thread is not None:
            return
        self._ocr_preloading = True
        self.ocr_model_status.setText("OCR：正在后台初始化模型…")
        thread = QThread(self)
        worker = OCRPreloadWorker(self.ocr_engine)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self._on_ocr_preload_progress)
        worker.ready.connect(self._on_ocr_preload_ready)
        worker.failed.connect(self._on_ocr_preload_failed)
        worker.ready.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_ocr_preload_thread_finished)
        self._ocr_preload_thread = thread
        self._ocr_preload_worker = worker
        thread.start()

    def _on_ocr_preload_progress(self, message: str) -> None:
        self.ocr_model_status.setText(f"OCR：{message}")
        self.statusBar().showMessage(message)
        self.startup_progress.emit(message)

    def _on_ocr_preload_ready(self) -> None:
        self._ocr_preloading = False
        self._ocr_preload_ready = True
        self.ocr_model_status.setText("OCR：模型已就绪")
        self.workflow_status.setText("OCR 模型已就绪，正在准备翻译模型…")
        self.statusBar().showMessage("OCR 模型已就绪", 4000)
        self.startup_progress.emit("OCR 已就绪，正在加载本地翻译模型…")
        self._start_translation_preload()

    def _on_ocr_preload_failed(self, message: str) -> None:
        self._ocr_preloading = False
        self.ocr_model_status.setText(f"OCR：后台初始化失败（首次截图时会重试）")
        self.statusBar().showMessage(f"OCR 初始化失败：{message}", 10000)
        self.startup_progress.emit("OCR 初始化未完成，正在继续准备翻译模型…")
        self._start_translation_preload()

    def _on_ocr_preload_thread_finished(self) -> None:
        self._ocr_preload_worker = None
        self._ocr_preload_thread = None

    def _start_translation_preload(self) -> None:
        if self._translation_preload_thread is not None:
            return
        self.translation_model_status.setText("翻译：正在后台初始化当前模型…")
        thread = QThread(self)
        worker = TranslationPreloadWorker(self.translation_engine)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.ready.connect(self._on_translation_preload_ready)
        worker.failed.connect(self._on_translation_preload_failed)
        worker.ready.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_translation_preload_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._translation_preload_thread = thread
        self._translation_preload_worker = worker
        thread.start()

    def _on_translation_preload_ready(self, message: str) -> None:
        self.translation_model_status.setText(f"翻译：{message}")
        self.startup_progress.emit(message)
        self._finish_startup()

    def _on_translation_preload_failed(self, message: str) -> None:
        self.translation_model_status.setText(f"翻译：预加载失败，首次翻译时重试（{message}）")
        self.statusBar().showMessage(f"翻译模型初始化失败：{message}", 10000)
        self.startup_progress.emit("翻译模型预加载失败，首次翻译时会重试")
        self._finish_startup()

    def _on_translation_preload_thread_finished(self) -> None:
        self._translation_preload_worker = None
        self._translation_preload_thread = None

    def _finish_startup(self) -> None:
        if not self._startup_pending:
            return
        self._startup_pending = False
        self.workflow_status.setText("准备就绪 · OCR 与翻译环境已检查")
        self.statusBar().showMessage("SnapTranslate 已准备就绪", 4000)
        self.startup_progress.emit("启动完成")
        self.startup_finished.emit()

    def start_screenshot(self) -> None:
        if self._ocr_preloading:
            self.statusBar().showMessage("OCR 模型正在后台初始化，请稍后再截图", 3000)
            return
        if self._translation_preload_thread is not None and self._translation_preload_thread.isRunning():
            self.statusBar().showMessage("翻译模型正在后台初始化，请稍后再截图", 3000)
            return
        if self._overlay is not None:
            return
        if self._worker_thread is not None and self._worker_thread.isRunning():
            self.statusBar().showMessage("请等待当前任务完成", 3000)
            return
        self.hide()
        self._overlay = ScreenshotOverlay()
        self._overlay.region_selected.connect(self._on_region_selected)
        self._overlay.cancelled.connect(self._on_capture_cancelled)
        self._overlay.show()
        self._overlay.activateWindow()
        self._overlay.setFocus()

    def _on_capture_cancelled(self) -> None:
        self._overlay = None
        self.show()
        self.raise_()
        self.activateWindow()
        self.statusBar().showMessage("已取消截图", 2500)

    def _on_region_selected(self, left: int, top: int, width: int, height: int) -> None:
        self._overlay = None
        self.show()
        self.raise_()
        self.activateWindow()
        try:
            self._temporary_image = capture_region(left, top, width, height)
        except Exception as exc:
            QMessageBox.critical(self, "截图失败", str(exc))
            return
        self._run_screenshot_pipeline(self._temporary_image)

    def _run_screenshot_pipeline(self, image_path: Path) -> None:
        if self._worker_thread is not None and self._worker_thread.isRunning():
            return
        self.capture_button.setEnabled(False)
        self.translate_again_button.setEnabled(False)
        self.ocr_output.clear()
        self.translation_output.clear()
        self.translation_hint.setText("处理中…")
        thread = QThread(self)
        worker = ScreenshotTranslationWorker(
            image_path,
            self.ocr_engine,
            self.translation_engine,
            str(self.capture_source.currentData()),
            str(self.capture_target.currentData()),
        )
        self._active_task = {
            "type": "截图翻译",
            "source": str(self.capture_source.currentData()),
            "target": str(self.capture_target.currentData()),
        }
        self.workflow_status.setText("正在启动 OCR…")
        self._connect_worker(thread, worker)

    def _translate_current_ocr(self) -> None:
        text = self.ocr_output.toPlainText().strip()
        if not text:
            self.translation_hint.setText("没有可翻译的原文")
            return
        self._start_text_worker(
            text,
            str(self.capture_source.currentData()),
            str(self.capture_target.currentData()),
            self.translation_output,
            self.translation_hint,
            self.translate_again_button,
        )

    def _translate_text(self) -> None:
        text = self.text_input.toPlainText().strip()
        if not text:
            self.text_translation_status.setText("请先输入需要翻译的文字")
            return
        self._start_text_worker(
            text,
            str(self.text_source.currentData()),
            str(self.text_target.currentData()),
            self.text_translation_output,
            self.text_translation_status,
            self.text_translate_button,
        )

    def _start_text_worker(
        self, text: str, source: str, target: str,
        output: QPlainTextEdit, status: QLabel, button: QPushButton,
    ) -> None:
        if self._translation_preload_thread is not None and self._translation_preload_thread.isRunning():
            status.setText("翻译模型正在后台初始化，请稍后重试")
            self.statusBar().showMessage("翻译模型正在后台初始化，请稍后重试", 3000)
            return
        if self._worker_thread is not None and self._worker_thread.isRunning():
            self.statusBar().showMessage("请等待当前任务完成", 2500)
            return
        output.clear()
        status.setText("正在本地翻译…")
        self._active_text_output = output
        self._active_text_status = status
        self._active_task = {
            "type": "截图重新翻译" if output is self.translation_output else "文本翻译",
            "source": source,
            "target": target,
            "original": text,
        }
        button.setEnabled(False)
        thread = QThread(self)
        worker = TextTranslationWorker(
            text, self.translation_engine, source, target, output, status
        )
        self._connect_worker(thread, worker, button)

    def _connect_worker(
        self, thread: QThread, worker: QObject,
        button: QPushButton | None = None,
    ) -> None:
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        if isinstance(worker, ScreenshotTranslationWorker):
            worker.ocr_finished.connect(self.ocr_output.setPlainText)
            worker.translation_finished.connect(self.translation_output.setPlainText)
            worker.progress.connect(self._on_screenshot_progress)
            worker.translation_finished.connect(self._on_screenshot_translation_finished)
            worker.failed.connect(self._on_screenshot_failed)
            worker.translation_finished.connect(thread.quit)
        else:
            worker.finished.connect(self._on_text_translation_finished)
            worker.failed.connect(self._on_text_translation_failed)
            worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.failed.connect(self._on_worker_error)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_worker_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._worker_thread = thread
        self._worker = worker
        self._active_button = button
        thread.start()

    def _on_text_translation_finished(self, text: str) -> None:
        if self._active_text_output is not None:
            self._active_text_output.setPlainText(text)
        if self._active_text_status is not None:
            self._active_text_status.setText("翻译完成")
        if self._active_task is not None:
            self._record_recent_task(
                self._active_task["type"],
                self._active_task["source"],
                self._active_task["target"],
                self._active_task.get("original", ""),
                text,
            )
        self._active_task = None

    def _on_text_translation_failed(self, message: str) -> None:
        if self._active_text_status is not None:
            self._active_text_status.setText(f"翻译失败：{message}")
        self._active_task = None

    def _on_screenshot_translation_finished(self, text: str) -> None:
        message = "翻译完成" if text else "没有识别到可翻译文字"
        self.translation_hint.setText(message)
        self.workflow_status.setText(message)
        if text and self._active_task is not None:
            self._record_recent_task(
                self._active_task["type"],
                self._active_task["source"],
                self._active_task["target"],
                self.ocr_output.toPlainText(),
                text,
            )
        self._active_task = None

    def _on_screenshot_progress(self, message: str) -> None:
        self.workflow_status.setText(message)
        self.translation_hint.setText(message)

    def _on_screenshot_failed(self, message: str) -> None:
        self.translation_hint.setText(f"翻译/识别失败：{message}")
        self.workflow_status.setText("任务未完成")
        self._active_task = None

    def _on_worker_error(self, message: str) -> None:
        self.statusBar().showMessage(message, 10000)

    def _on_worker_thread_finished(self) -> None:
        self.capture_button.setEnabled(True)
        self.translate_again_button.setEnabled(True)
        if getattr(self, "_active_button", None) is not None:
            self._active_button.setEnabled(True)
            self._active_button = None
        if self._temporary_image is not None:
            self._temporary_image.unlink(missing_ok=True)
            self._temporary_image = None
        self._worker_thread = None
        self._worker = None
        if self._active_text_output is not None and self._active_text_status is not None:
            if self._active_text_output.toPlainText():
                self._active_text_status.setText("翻译完成")

    def _refresh_translation_status(self) -> None:
        model_id = self.translation_engine.selected_model_id
        if self.translation_engine.is_model_installed:
            detail = f"当前模型：{model_id} · CPU INT8 · 本地离线"
        else:
            detail = (
                f"当前模型：{model_id} · 尚未安装。"
                "请在设置中导入或安装模型包；翻译时不会自动联网下载。"
            )
        self.translation_model_status.setText(f"翻译：{detail}")
        self.text_translation_status.setText(detail)
        if hasattr(self, "model_active_status"):
            self.model_active_status.setText(detail)

    @staticmethod
    def _copy(editor: QPlainTextEdit) -> None:
        QApplication.clipboard().setText(editor.toPlainText())

    def _select_navigation(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for button_index, button in enumerate(self._nav_buttons):
            button.setChecked(button_index == index)
        if index == 2 and self.recent_tasks_list.count() == 0:
            self.recent_tasks_empty.show()
            self.recent_task_detail.clear()
        if index == 3 and not self._model_catalog_loaded:
            self._start_model_management("refresh")

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._hotkey is not None:
            self._hotkey.close()
        if self._worker_thread is not None and self._worker_thread.isRunning():
            self._worker_thread.quit()
            self._worker_thread.wait()
        if self._model_thread is not None and self._model_thread.isRunning():
            self._model_thread.quit()
            self._model_thread.wait()
        if self._ocr_preload_thread is not None and self._ocr_preload_thread.isRunning():
            self._ocr_preload_thread.quit()
            self._ocr_preload_thread.wait()
        if self._translation_preload_thread is not None and self._translation_preload_thread.isRunning():
            self._translation_preload_thread.quit()
            self._translation_preload_thread.wait()
        super().closeEvent(event)
