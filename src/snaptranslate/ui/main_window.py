"""Main SnapTranslate window: screenshot OCR, offline translation, and settings."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QSettings, QStandardPaths, QSize, Qt, Signal, QTimer
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QKeySequenceEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QMenu,
    QSystemTrayIcon,
    QStackedWidget,
    QPlainTextEdit,
    QProgressBar,
    QSizePolicy,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from snaptranslate.app_paths import resource_path
from snaptranslate.core.capture.screen_capture import capture_region
from snaptranslate.core.ocr.paddle_ocr_engine import PaddleOCREngine
from snaptranslate.core.translation.language import LANGUAGES
from snaptranslate.core.translation.model_based_engine import ModelBasedTranslationEngine
from snaptranslate.ui.global_hotkey import GlobalHotkey
from snaptranslate.ui.model_actions import model_action_visibility
from snaptranslate.ui.branding import StartupLogo, create_app_icon
from snaptranslate.ui.screenshot_overlay import ScreenshotOverlay
from snaptranslate.ui.theme import build_stylesheet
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
        self._allow_close = False
        self._tray_icon: QSystemTrayIcon | None = None
        self.resize(1180, 760)
        self.setMinimumSize(900, 620)

        self.settings = QSettings("SnapTranslate", "SnapTranslate")
        self.ocr_engine = PaddleOCREngine()
        app_data = Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation
        ))
        self.translation_model_root = app_data / "models" / "translation"
        self.translation_catalog_path = resource_path("models/translation_catalog.json")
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
        self._translation_preloading = False
        self._startup_pending = False
        self._worker: ScreenshotTranslationWorker | TextTranslationWorker | None = None
        self._model_thread: QThread | None = None
        self._model_worker: ModelManagementWorker | None = None
        self._close_after_model_thread = False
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
        sidebar.setFixedWidth(232)
        sidebar.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 24, 16, 18)
        side.setSpacing(8)

        brand_row = QWidget()
        brand_layout = QHBoxLayout(brand_row)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(9)
        brand_layout.addWidget(StartupLogo(size=(34, 28)))
        brand = QLabel('<span style="color:#E6E8EB">Snap</span><span style="color:#C2410C">Translate</span>')
        brand.setTextFormat(Qt.TextFormat.RichText)
        brand.setObjectName("brand")
        brand.setMinimumWidth(150)
        brand.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        brand_layout.addWidget(brand)
        brand_layout.addStretch()
        side.addWidget(brand_row)
        tagline = QLabel("OFFLINE TRANSLATOR")
        tagline.setObjectName("tagline")
        tagline_font = QFont(tagline.font())
        tagline_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
        tagline.setFont(tagline_font)
        side.addWidget(tagline)
        side.addSpacing(28)

        nav_items = (
            ("⌖", "截图翻译"),
            ("文A", "文本翻译"),
            ("◷", "历史记录"),
            ("☷", "设置"),
        )
        for index, (glyph, title) in enumerate(nav_items):
            button = QPushButton(title)
            icon_size = 26 if glyph in {"⌖", "文A"} else 24
            icon_pixmap = QPixmap(icon_size, icon_size)
            icon_pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(icon_pixmap)
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            painter.setPen(QColor("#E6E8EB"))
            icon_font = QFont(button.font())
            icon_font.setPointSize(12 if glyph == "文A" else (19 if glyph == "⌖" else 17))
            icon_font.setBold(glyph == "文A")
            painter.setFont(icon_font)
            painter.drawText(icon_pixmap.rect(), Qt.AlignmentFlag.AlignCenter, glyph)
            painter.end()
            button.setIcon(QIcon(icon_pixmap))
            button.setIconSize(QSize(icon_size, icon_size))
            button.setObjectName("navButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setCheckable(True)
            button.clicked.connect(
                lambda checked=False, selected=index: self._select_navigation(selected)
            )
            side.addWidget(button)
            self._nav_buttons.append(button)
        self._nav_buttons[0].setChecked(True)
        # Keep a stable footer after startup; sidebar layout remains independent
        # of transient initialization messages.
        side.addStretch(1)

        self.local_badge = QLabel("●  离线可用\n翻译模型状态检查中…")
        self.local_badge.setObjectName("localBadge")
        self.local_badge.setMinimumHeight(56)
        self.local_badge.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.local_badge.setTextFormat(Qt.TextFormat.RichText)
        self.local_badge.setWordWrap(True)
        side.addWidget(self.local_badge)

        central = QWidget()
        central.setObjectName("centralWidget")
        central.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(sidebar, 0)
        root.addWidget(self.pages, 1)
        root.setStretch(0, 0)
        root.setStretch(1, 1)
        self.setCentralWidget(central)
        self.setStyleSheet(build_stylesheet())
        # Let the central layout reach the bottom edge. The persistent offline
        # status card already lives inside the sidebar, so a separate QMainWindow
        # status bar would create a visually detached strip beneath it.
        self.statusBar().hide()
        self._setup_tray_icon()
        self._register_global_hotkey(self._saved_hotkey())
        self._refresh_translation_status()
        if auto_startup:
            self.begin_startup()

    @staticmethod
    def _stylesheet() -> str:
        return build_stylesheet()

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
        page.setObjectName("page")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        header.addLayout(self._page_header(
            "截图翻译", "框选屏幕内容，自动识别文字并使用本地模型翻译。"
        ), 1)
        action_group = QHBoxLayout()
        action_group.setSpacing(10)
        self.capture_button = QPushButton("开始截图")
        self.capture_button.setObjectName("primaryButton")
        self.capture_button.setFixedHeight(40)
        self.capture_button.clicked.connect(self.start_screenshot)
        action_group.addWidget(self.capture_button)
        self._hotkey_keycaps_layout = QHBoxLayout()
        self._hotkey_keycaps_layout.setSpacing(4)
        shortcut_hint = QLabel()
        shortcut_hint.setObjectName("keycap")
        shortcut_hint.setToolTip("截图快捷键，可在设置中修改")
        shortcut_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        shortcut_hint.setFixedHeight(40)
        self._hotkey_keycaps_widgets: list[QLabel] = [shortcut_hint]
        self._hotkey_keycaps_layout.addWidget(shortcut_hint)
        action_group.addLayout(self._hotkey_keycaps_layout)
        layout.addLayout(header)

        self.capture_busy = QProgressBar()
        self.capture_busy.setRange(0, 0)
        self.capture_busy.setTextVisible(False)
        self.capture_busy.hide()
        layout.addWidget(self.capture_busy)

        panes = QHBoxLayout()
        panes.setSpacing(16)

        original_panel = QFrame()
        original_panel.setObjectName("panel")
        original_layout = QVBoxLayout(original_panel)
        original_layout.setContentsMargins(16, 14, 16, 12)
        original_layout.setSpacing(8)
        original_header = QHBoxLayout()
        original_title = QLabel("原文")
        original_title.setObjectName("panelTitle")
        original_header.addWidget(original_title)
        self.capture_source = self._language_selector("auto")
        self.capture_source.setMinimumWidth(132)
        original_header.addWidget(self.capture_source)
        original_header.addStretch()
        copy_original = QPushButton("复制原文")
        copy_original.clicked.connect(
            lambda: self._copy_with_feedback(self.ocr_output, copy_original, "复制原文")
        )
        original_header.addWidget(copy_original)
        original_layout.addLayout(original_header)
        self.ocr_output = QPlainTextEdit()
        self.ocr_output.setPlaceholderText("")
        self.ocr_output.setObjectName("editor")
        original_editor, self.capture_empty_label = self._editor_with_empty_state(
            self.ocr_output,
            "按快捷键框选屏幕上的文字"
        )
        original_layout.addWidget(original_editor, 1)
        original_footer = QHBoxLayout()
        self.ocr_count_label = QLabel("0 字")
        self.ocr_count_label.setObjectName("charCount")
        original_footer.addWidget(self.ocr_count_label)
        original_footer.addStretch()
        original_layout.addLayout(original_footer)
        self.ocr_output.textChanged.connect(
            lambda: self._update_character_count(self.ocr_output, self.ocr_count_label)
        )

        swap_column = QVBoxLayout()
        swap_column.addStretch()
        self.capture_swap_button = QPushButton("⇄")
        self.capture_swap_button.setObjectName("swapButton")
        self.capture_swap_button.setFixedSize(32, 32)
        self.capture_swap_button.setToolTip("交换原文和译文语言；自动识别时不可交换")
        self.capture_swap_button.clicked.connect(
            lambda: self._swap_languages(self.capture_source, self.capture_target)
        )
        swap_column.addWidget(self.capture_swap_button)
        swap_column.addStretch()

        translated_panel = QFrame()
        translated_panel.setObjectName("panel")
        translated_layout = QVBoxLayout(translated_panel)
        translated_layout.setContentsMargins(16, 14, 16, 12)
        translated_layout.setSpacing(8)
        translated_header = QHBoxLayout()
        translated_title = QLabel("译文")
        translated_title.setObjectName("panelTitle")
        translated_header.addWidget(translated_title)
        self.capture_target = self._target_language_selector()
        self.capture_target.setMinimumWidth(132)
        translated_header.addWidget(self.capture_target)
        translated_header.addStretch()
        self.translate_again_button = QPushButton("重新翻译")
        self.translate_again_button.clicked.connect(self._translate_current_ocr)
        translated_header.addWidget(self.translate_again_button)
        copy_translation = QPushButton("复制译文")
        copy_translation.clicked.connect(
            lambda: self._copy_with_feedback(
                self.translation_output, copy_translation, "复制译文"
            )
        )
        translated_header.addWidget(copy_translation)
        translated_layout.addLayout(translated_header)
        self.translation_output = QPlainTextEdit()
        self.translation_output.setReadOnly(True)
        self.translation_output.setPlaceholderText("")
        self.translation_output.setObjectName("editor")
        translated_editor, self.translation_empty_label = self._editor_with_empty_state(
            self.translation_output, "译文会显示在这里"
        )
        translated_layout.addWidget(translated_editor, 1)
        translated_footer = QHBoxLayout()
        self.translation_hint = QLabel("等待截图")
        self.translation_hint.setObjectName("statusPill")
        self._set_status_pill(self.translation_hint, "等待截图", "idle")
        translated_footer.addWidget(self.translation_hint)
        translated_footer.addStretch()
        translated_layout.addLayout(translated_footer)

        panes.addWidget(original_panel, 1)
        panes.addLayout(swap_column)
        panes.addWidget(translated_panel, 1)
        layout.addLayout(panes, 1)

        workflow = QHBoxLayout()
        self._pipeline_states = ["pending", "pending", "pending"]
        self._pipeline_step_labels: list[QLabel] = []
        for index, title in enumerate(("截图", "识别", "翻译")):
            step = QLabel()
            step.setObjectName("pipelineStep")
            self._pipeline_step_labels.append(step)
            workflow.addWidget(step)
            if index < 2:
                separator = QLabel("→")
                separator.setObjectName("muted")
                workflow.addWidget(separator)
        self.workflow_status = QLabel("准备就绪 · 首次运行会初始化 OCR 模型")
        self.workflow_status.setObjectName("statusHint")
        workflow.addWidget(self.workflow_status, 1)
        layout.addLayout(workflow)

        capture_actions = QHBoxLayout()
        capture_actions.setSpacing(10)
        capture_actions.addLayout(action_group)
        capture_actions.addStretch()
        layout.addLayout(capture_actions)

        self.capture_source.currentIndexChanged.connect(self._update_capture_swap_state)
        self.capture_target.currentIndexChanged.connect(self._update_capture_swap_state)
        self._render_pipeline_steps()
        self._update_capture_swap_state()
        self._refresh_hotkey_display()
        return page

    def _editor_with_empty_state(
        self, editor: QPlainTextEdit, message: str
    ) -> tuple[QWidget, QLabel]:
        container = QWidget()
        stack = QStackedLayout(container)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setStackingMode(QStackedLayout.StackingMode.StackAll)
        stack.addWidget(editor)
        empty = QLabel(message)
        empty.setObjectName("emptyState")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        stack.addWidget(empty)
        empty.setVisible(not bool(editor.toPlainText().strip()))
        editor.textChanged.connect(
            lambda: empty.setVisible(not bool(editor.toPlainText().strip()))
        )
        return container, empty

    def _update_character_count(
        self, editor: QPlainTextEdit, label: QLabel
    ) -> None:
        label.setText(f"{len(editor.toPlainText())} 字")

    def _set_status_pill(self, label: QLabel, message: str, state: str) -> None:
        label.setText(message)
        label.setProperty("status", state)
        label.style().unpolish(label)
        label.style().polish(label)
        label.update()

    def _copy_with_feedback(
        self, editor: QPlainTextEdit, button: QPushButton, default_text: str
    ) -> None:
        QApplication.clipboard().setText(editor.toPlainText())
        button.setText("已复制 ✓")
        QTimer.singleShot(1500, lambda: button.setText(default_text))

    def _refresh_hotkey_display(self) -> None:
        if not hasattr(self, "_hotkey_keycaps_layout"):
            return
        shortcut = self._saved_hotkey()
        if self._hotkey_keycaps_widgets:
            self._hotkey_keycaps_widgets[0].setText(f"快捷键  {shortcut.replace('+', ' + ')}")
        if hasattr(self, "capture_empty_label"):
            self.capture_empty_label.setText(
                f"按 {shortcut} 框选屏幕上的文字"
            )

    def _update_capture_swap_state(self, *_args) -> None:
        if hasattr(self, "capture_swap_button"):
            automatic = self.capture_source.currentData() == "auto"
            self.capture_swap_button.setEnabled(not automatic)
            self.capture_swap_button.setToolTip(
                "源语言为自动识别时不能交换" if automatic else "交换原文和译文语言"
            )

    @staticmethod
    def _swap_languages(source: QComboBox, target: QComboBox) -> None:
        source_code = source.currentData()
        target_code = target.currentData()
        if source_code == "auto" or not target_code:
            return
        source_index = source.findData(target_code)
        target_index = target.findData(source_code)
        if source_index >= 0 and target_index >= 0:
            source.setCurrentIndex(source_index)
            target.setCurrentIndex(target_index)

    def _update_text_swap_state(self, *_args) -> None:
        automatic = self.text_source.currentData() == "auto"
        self.text_swap_button.setEnabled(not automatic)
        self.text_swap_button.setToolTip(
            "源语言为自动识别时不能交换" if automatic else "交换源语言和目标语言"
        )

    def _render_pipeline_steps(self) -> None:
        symbols = {"pending": "○", "running": "●", "done": "✓", "failed": "✕"}
        for label, title, state in zip(
            self._pipeline_step_labels, ("截图", "识别", "翻译"), self._pipeline_states
        ):
            label.setText(f"{symbols[state]}  {title}")
            label.setProperty("status", state)
            label.style().unpolish(label)
            label.style().polish(label)

    def _build_text_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("page")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(16)
        layout.addLayout(self._page_header(
            "文本翻译",
            "支持 100 种语言；自动识别中文、English、日本語，其他语言请手动选择源语言。"
        ))

        panes = QHBoxLayout()
        panes.setSpacing(16)

        source_panel = QFrame()
        source_panel.setObjectName("panel")
        source_layout = QVBoxLayout(source_panel)
        source_layout.setContentsMargins(16, 14, 16, 12)
        source_layout.setSpacing(8)
        source_header = QHBoxLayout()
        source_title = QLabel("输入文本")
        source_title.setObjectName("panelTitle")
        source_header.addWidget(source_title)
        self.text_source = self._language_selector("auto")
        self.text_source.setMinimumWidth(104)
        source_header.addWidget(self.text_source)
        source_header.addStretch()
        clear_button = QPushButton("清空")
        source_header.addWidget(clear_button)
        source_layout.addLayout(source_header)
        self.text_input = QPlainTextEdit()
        self.text_input.setPlaceholderText("")
        self.text_input.setObjectName("editor")
        source_editor, self.text_empty_label = self._editor_with_empty_state(
            self.text_input, "输入或粘贴文字，自动识别语言"
        )
        source_layout.addWidget(source_editor, 1)
        source_footer = QHBoxLayout()
        self.text_input_count = QLabel("0 字")
        self.text_input_count.setObjectName("charCount")
        source_footer.addWidget(self.text_input_count)
        source_footer.addStretch()
        source_layout.addLayout(source_footer)
        self.text_input.textChanged.connect(
            lambda: self._update_character_count(self.text_input, self.text_input_count)
        )
        clear_button.clicked.connect(self.text_input.clear)

        swap_column = QVBoxLayout()
        swap_column.addStretch()
        swap_button = QPushButton("⇄")
        self.text_swap_button = swap_button
        swap_button.setObjectName("swapButton")
        swap_button.setFixedSize(32, 32)
        swap_button.setToolTip("交换源语言和目标语言；自动识别时不可交换")
        swap_button.clicked.connect(
            lambda: self._swap_languages(self.text_source, self.text_target)
        )
        swap_column.addWidget(swap_button)
        swap_column.addStretch()

        target_panel = QFrame()
        target_panel.setObjectName("panel")
        target_layout = QVBoxLayout(target_panel)
        target_layout.setContentsMargins(16, 14, 16, 12)
        target_layout.setSpacing(8)
        target_header = QHBoxLayout()
        target_title = QLabel("译文")
        target_title.setObjectName("panelTitle")
        target_header.addWidget(target_title)
        self.text_target = self._target_language_selector()
        self.text_target.setMinimumWidth(104)
        target_header.addWidget(self.text_target)
        target_header.addStretch()
        copy = QPushButton("复制译文")
        copy.clicked.connect(
            lambda: self._copy_with_feedback(
                self.text_translation_output, copy, "复制译文"
            )
        )
        target_header.addWidget(copy)
        target_layout.addLayout(target_header)
        self.text_translation_output = QPlainTextEdit()
        self.text_translation_output.setReadOnly(True)
        self.text_translation_output.setPlaceholderText("")
        self.text_translation_output.setObjectName("editor")
        target_editor, self.text_translation_empty_label = self._editor_with_empty_state(
            self.text_translation_output, "译文会显示在这里"
        )
        target_layout.addWidget(target_editor, 1)
        target_footer = QHBoxLayout()
        self.text_translation_status = QLabel("等待输入")
        self.text_translation_status.setObjectName("statusPill")
        self._set_status_pill(self.text_translation_status, "等待输入", "idle")
        target_footer.addWidget(self.text_translation_status)
        target_footer.addStretch()
        target_layout.addLayout(target_footer)

        panes.addWidget(source_panel, 1)
        panes.addLayout(swap_column)
        panes.addWidget(target_panel, 1)
        layout.addLayout(panes, 1)

        actions = QHBoxLayout()
        self.text_translate_button = QPushButton("开始翻译")
        self.text_translate_button.setObjectName("primaryButton")
        self.text_translate_button.setToolTip("开始翻译（Ctrl+Enter）")
        self.text_translate_button.clicked.connect(self._translate_text)
        actions.addWidget(self.text_translate_button)
        shortcut_hint = QLabel("Ctrl + Enter")
        shortcut_hint.setObjectName("keycap")
        actions.addWidget(shortcut_hint)
        actions.addStretch()
        layout.addLayout(actions)
        shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        shortcut.activated.connect(self._translate_text)
        self._text_translate_shortcut = shortcut
        self.text_source.currentIndexChanged.connect(self._update_text_swap_state)
        self.text_target.currentIndexChanged.connect(self._update_text_swap_state)
        self._update_text_swap_state()
        return page

    def _build_history_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("page")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(16)
        layout.addLayout(self._page_header(
            "历史记录", "仅显示当前程序运行期间的任务，关闭程序后自动清空。"
        ))
        panel, panel_layout = self._panel("最近任务")
        self.recent_tasks_empty = QLabel(
            "◷  还没有历史记录\n本次会话完成的翻译任务会显示在这里，关闭程序后自动清空。"
        )
        self.recent_tasks_empty.setObjectName("emptyState")
        self.recent_tasks_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.recent_tasks_empty.setWordWrap(True)
        self.recent_tasks_empty.setStyleSheet("font-size: 12pt;")
        self.recent_tasks_empty.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        panel_layout.addWidget(self.recent_tasks_empty, 1)
        self.recent_tasks_panel = panel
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
        self.recent_task_detail.hide()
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
        self.recent_task_detail.show()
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
        page.setObjectName("page")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 22)
        layout.setSpacing(16)
        layout.addLayout(self._page_header("设置", "管理快捷键与本地模型状态。"))

        hotkey_panel, hotkey_layout = self._panel("全局截图快捷键", "设置一个全局组合键，随时框选屏幕上的文字。")
        hint = QLabel("即使软件在后台运行，也可以使用快捷键快速框选屏幕。")
        hint.setObjectName("muted")
        self.hotkey_input = QKeySequenceEdit(QKeySequence(self._saved_hotkey()))
        self.hotkey_input.setMaximumSequenceLength(1)
        self.hotkey_input.setMaximumWidth(280)
        self.hotkey_input.setToolTip("点击后直接按下要设置的组合键，修改后自动保存")
        # Wait until the full key combination has been entered. Saving on
        # keySequenceChanged can capture the intermediate "Ctrl" state before
        # the user presses the remaining key (for example, O in Ctrl+O).
        self.hotkey_input.editingFinished.connect(self.save_hotkey)
        hotkey_row = QHBoxLayout()
        hotkey_row.addWidget(self.hotkey_input)
        hotkey_row.addStretch()
        hotkey_layout.addWidget(hint)
        hotkey_layout.addLayout(hotkey_row)
        self.hotkey_status_label = QLabel("全局快捷键状态检查中…")
        self.hotkey_status_label.setObjectName("muted")
        self.hotkey_status_label.setWordWrap(True)
        hotkey_layout.addWidget(self.hotkey_status_label)
        hotkey_example = QLabel("点击输入框后按下完整组合键，例如 Ctrl + O；录入完成后自动保存")
        hotkey_example.setObjectName("muted")
        hotkey_layout.addWidget(hotkey_example)
        layout.addWidget(hotkey_panel)

        model_panel, model_layout = self._panel("本地模型", "管理离线翻译模型。模型安装完成后，翻译内容不会上传到网络。")
        self.ocr_model_status = QLabel("OCR：按需加载，首次识别需要初始化模型")
        self.translation_model_status = QLabel("翻译：检查中…")
        self.ocr_model_status.setObjectName("muted")
        self.translation_model_status.setObjectName("muted")
        model_layout.addWidget(self.ocr_model_status)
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
        self.model_catalog_status = QLabel("进入设置时自动读取模型状态。")
        self.model_catalog_status.setWordWrap(True)
        self.model_catalog_status.setObjectName("muted")
        model_layout.addWidget(self.model_catalog_status)
        model_hint = QLabel("模型目录刷新和下载需要网络；模型安装完成后，翻译过程可完全离线运行。")
        model_hint.setObjectName("muted")
        model_hint.setWordWrap(True)
        model_layout.addWidget(model_hint)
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
        if (
            not model_id
            or model_id in self._protected_model_ids
            or model_id == self.translation_engine.selected_model_id
        ):
            return
        if (
            (self._worker_thread is not None and self._worker_thread.isRunning())
            or self._translation_preloading
        ):
            QMessageBox.warning(
                self,
                "暂时无法卸载",
                "当前正在翻译或加载模型，请等待操作完成后再卸载。",
            )
            return
        label = self.model_direction_combo.currentText()
        answer = QMessageBox.question(
            self,
            "确认彻底卸载模型",
            f"确定彻底卸载 {label}？\n将删除模型文件、已下载的 ZIP 压缩包和未完成的断点续传文件。卸载后需要重新导入或下载才能使用。",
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
            if action == "remove" and (
                model_id in self._protected_model_ids
                or model_id == self.translation_engine.selected_model_id
                or (
                    self._worker_thread is not None
                    and self._worker_thread.isRunning()
                )
                or self._translation_preloading
            ):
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
        worker = ModelManagementWorker(
            action,
            model_id,
            archive_path,
            active_model_id=self.translation_engine.selected_model_id,
        )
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
        (
            can_download,
            can_import,
            can_activate,
            can_remove,
        ) = model_action_visibility(
            model_id,
            self._installed_model_ids,
            self._downloadable_model_ids,
            self._protected_model_ids,
            self.translation_engine.selected_model_id,
        )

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
        if self._close_after_model_thread:
            return
        self.model_catalog_status.setText(f"模型操作失败：{message}")
        self.statusBar().showMessage(f"模型操作失败：{message}", 10000)

    def _on_model_thread_finished(self) -> None:
        self._update_model_install_button()
        self._model_thread = None
        self._model_worker = None
        if self._close_after_model_thread:
            self._close_after_model_thread = False
            self._allow_close = True
            QTimer.singleShot(0, self.close)

    def _saved_hotkey(self) -> str:
        return str(self.settings.value("shortcuts/screenshot", "Ctrl+Shift+S"))

    def _register_global_hotkey(self, shortcut: str) -> None:
        try:
            hotkey = GlobalHotkey(shortcut)
            hotkey.activated.connect(self.start_screenshot)
            self._hotkey = hotkey
            if hasattr(self, "hotkey_status_label"):
                self.hotkey_status_label.setText(f"全局快捷键已启用：{shortcut}")
        except (RuntimeError, ValueError, OSError) as exc:
            self._hotkey = None
            if hasattr(self, "hotkey_status_label"):
                self.hotkey_status_label.setText(
                    f"全局快捷键未启用：{exc} 请在上方输入框中更换快捷键。"
                )
            self.statusBar().showMessage(f"全局快捷键不可用：{exc}", 10000)

    def save_hotkey(self) -> None:
        shortcut = self.hotkey_input.keySequence().toString(
            QKeySequence.SequenceFormat.PortableText
        ).strip()
        old_shortcut = self._saved_hotkey()
        if not shortcut:
            self.hotkey_input.setKeySequence(QKeySequence(old_shortcut))
            return
        if QKeySequence(shortcut) == QKeySequence(old_shortcut):
            return

        # Register the candidate first. If another app owns it, the existing
        # shortcut remains registered and the saved preference is untouched.
        old_hotkey = self._hotkey
        try:
            candidate = GlobalHotkey(shortcut)
        except (RuntimeError, ValueError, OSError) as exc:
            self.hotkey_input.setKeySequence(QKeySequence(old_shortcut))
            if hasattr(self, "hotkey_status_label"):
                self.hotkey_status_label.setText(
                    f"快捷键 {shortcut} 注册失败：{exc} 原快捷键 {old_shortcut} 仍然保留。"
                )
            QMessageBox.warning(
                self, "快捷键设置失败",
                f"{exc}\n原快捷键 {old_shortcut} 未更改，请尝试其他组合键。"
            )
            return

        candidate.activated.connect(self.start_screenshot)
        if old_hotkey is not None:
            old_hotkey.close()
        self._hotkey = candidate
        if hasattr(self, "hotkey_status_label"):
            self.hotkey_status_label.setText(f"全局快捷键已启用：{shortcut}")
        self.settings.setValue("shortcuts/screenshot", shortcut)
        self.settings.sync()
        self._refresh_hotkey_display()
        self.statusBar().showMessage(f"已保存全局截图快捷键：{shortcut}", 5000)

    def begin_startup(self) -> None:
        """Run OCR and translation initialization sequentially in background threads."""
        if self._startup_pending:
            return
        self._startup_pending = True
        # Load CTranslate2 before PaddlePaddle. Both packages ship an Intel
        # OpenMP runtime, and importing Paddle first can make the newer
        # CTranslate2 runtime fail to resolve OpenMP symbols on Windows.
        self.startup_progress.emit("正在初始化本地翻译模型…")
        self.workflow_status.setText("正在初始化本地翻译模型…")
        self._start_translation_preload()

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
        self.workflow_status.setText("OCR 模型已就绪")
        self.statusBar().showMessage("OCR 模型已就绪", 4000)
        self.startup_progress.emit("OCR 模型已就绪")
        self._finish_startup()

    def _on_ocr_preload_failed(self, message: str) -> None:
        self._ocr_preloading = False
        self.ocr_model_status.setText(f"OCR：后台初始化失败（首次截图时会重试）")
        self.statusBar().showMessage(f"OCR 初始化失败：{message}", 10000)
        self.startup_progress.emit("OCR 初始化未完成，截图时会重试")
        self._finish_startup()

    def _on_ocr_preload_thread_finished(self) -> None:
        self._ocr_preload_worker = None
        self._ocr_preload_thread = None

    def _start_translation_preload(self) -> None:
        if self._translation_preload_thread is not None:
            return
        self._translation_preloading = True
        self.translation_model_status.setText("翻译：正在后台初始化当前模型…")
        thread = QThread(self)
        worker = TranslationPreloadWorker(self.translation_engine)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.ready.connect(self._on_translation_preload_ready)
        worker.failed.connect(self._on_translation_preload_failed)
        # This thread stays alive for the whole session on purpose. CTranslate2
        # builds an Intel OpenMP thread pool bound to the loading thread, and
        # letting that thread exit tears the pool down while the Qt main thread
        # is running, which aborts the process.
        self._translation_preload_thread = thread
        self._translation_preload_worker = worker
        thread.start()

    def _on_translation_preload_ready(self, message: str) -> None:
        self._translation_preloading = False
        self.translation_model_status.setText(f"翻译：{message}")
        self.startup_progress.emit(message)
        self._start_ocr_preload()

    def _on_translation_preload_failed(self, message: str) -> None:
        self._translation_preloading = False
        self.translation_model_status.setText(f"翻译：预加载失败，首次翻译时重试（{message}）")
        self.statusBar().showMessage(f"翻译模型初始化失败：{message}", 10000)
        self.startup_progress.emit("翻译模型预加载失败，首次翻译时会重试")
        self._start_ocr_preload()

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
        if self._translation_preloading:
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
        self._show_main_window()
        self.statusBar().showMessage("已取消截图", 2500)

    def _on_region_selected(self, left: int, top: int, width: int, height: int) -> None:
        self._overlay = None
        # The overlay only closes after this slot returns, so grabbing now would
        # capture its dimmed layer and the selection border, which makes OCR
        # miss text. Let the compositor drop the window first.
        QTimer.singleShot(
            200, lambda: self._capture_selected_region(left, top, width, height)
        )

    def _capture_selected_region(self, left: int, top: int, width: int, height: int) -> None:
        try:
            image = capture_region(left, top, width, height)
        except Exception as exc:
            self._show_main_window()
            QMessageBox.critical(self, "截图失败", str(exc))
            return
        self._show_main_window()
        self._temporary_image = image
        self._run_screenshot_pipeline(image)

    def _show_main_window(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def _run_screenshot_pipeline(self, image_path: Path) -> None:
        if self._worker_thread is not None and self._worker_thread.isRunning():
            return
        self.capture_button.setEnabled(False)
        self.translate_again_button.setEnabled(False)
        self.ocr_output.clear()
        self.translation_output.clear()
        self._pipeline_states = ["done", "running", "pending"]
        self._render_pipeline_steps()
        self.capture_busy.show()
        self._set_status_pill(self.translation_hint, "正在识别截图文字…", "processing")
        self._current_pipeline_step = 1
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
        if self._translation_preloading:
            status.setText("翻译模型正在后台初始化，请稍后重试")
            self.statusBar().showMessage("翻译模型正在后台初始化，请稍后重试", 3000)
            return
        if self._worker_thread is not None and self._worker_thread.isRunning():
            self.statusBar().showMessage("请等待当前任务完成", 2500)
            return
        output.clear()
        if status.objectName() == "statusPill":
            self._set_status_pill(status, "正在本地翻译…", "processing")
        else:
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
            worker.ocr_finished.connect(self._on_screenshot_ocr_step_finished)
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
            if self._active_text_status.objectName() == "statusPill":
                self._set_status_pill(self._active_text_status, "翻译完成", "success")
            else:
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
            if self._active_text_status.objectName() == "statusPill":
                self._set_status_pill(self._active_text_status, f"翻译失败：{message}", "failed")
            else:
                self._active_text_status.setText(f"翻译失败：{message}")
        self._active_task = None

    def _on_screenshot_ocr_step_finished(self, _text: str) -> None:
        self._pipeline_states = ["done", "done", "running"]
        self._current_pipeline_step = 2
        self._render_pipeline_steps()
        self._set_status_pill(self.translation_hint, "正在翻译…", "processing")

    def _on_screenshot_translation_finished(self, text: str) -> None:
        message = "翻译完成" if text else "没有识别到可翻译文字"
        self._pipeline_states = ["done", "done", "done"]
        self._render_pipeline_steps()
        self._set_status_pill(
            self.translation_hint, message, "success" if text else "idle"
        )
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

    def _on_screenshot_failed(self, message: str) -> None:
        if hasattr(self, "_pipeline_states"):
            failed_step = min(getattr(self, "_current_pipeline_step", 1), 2)
            self._pipeline_states[failed_step] = "failed"
            self._render_pipeline_steps()
        self._set_status_pill(self.translation_hint, f"翻译/识别失败：{message}", "failed")
        self.workflow_status.setText(f"任务未完成：{message}")
        self._active_task = None

    def _on_worker_error(self, message: str) -> None:
        self.statusBar().showMessage(message, 10000)

    def _on_worker_thread_finished(self) -> None:
        if hasattr(self, "capture_busy"):
            self.capture_busy.hide()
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
        if hasattr(self, "local_badge"):
            if self.translation_engine.is_model_installed:
                self.local_badge.setText('<span style="color:#1F7A4D">●</span>  离线可用<br><span style="color:#8E959F">翻译模型已安装 · 本地处理</span>')
            else:
                self.local_badge.setText('<span style="color:#8E959F">●</span>  未安装翻译模型<br><span style="color:#8E959F">安装模型后即可离线翻译</span>')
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
            self.recent_task_detail.hide()
            self.recent_task_detail.clear()
        if index == 3 and not self._model_catalog_loaded:
            self._start_model_management("refresh")

    def _setup_tray_icon(self) -> None:
        """Create a persistent notification-area icon for background operation."""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._tray_icon = None
            return
        tray = QSystemTrayIcon(self.windowIcon(), self)
        tray.setToolTip("SnapTranslate · 离线翻译")
        menu = QMenu(self)
        show_action = QAction("打开 SnapTranslate", self)
        show_action.triggered.connect(self._restore_from_tray)
        exit_action = QAction("退出程序", self)
        exit_action.triggered.connect(self._exit_from_tray)
        menu.addAction(show_action)
        menu.addSeparator()
        menu.addAction(exit_action)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray_icon = tray

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _exit_from_tray(self) -> None:
        self._allow_close = True
        self.close()

    def closeEvent(self, event) -> None:  # noqa: N802
        """Offer to hide to the notification area or fully exit."""
        if not self._allow_close:
            dialog = QMessageBox(self)
            dialog.setWindowTitle("关闭 SnapTranslate")
            dialog.setText("你希望如何处理 SnapTranslate？")
            dialog.setInformativeText(
                "最小化到托盘后，窗口会隐藏，只保留系统托盘图标；全局截图快捷键继续有效。"
            )
            minimize_button = dialog.addButton(
                "最小化到托盘", QMessageBox.ButtonRole.ActionRole
            )
            exit_button = dialog.addButton(
                "退出程序", QMessageBox.ButtonRole.DestructiveRole
            )
            dialog.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            dialog.setDefaultButton(minimize_button)
            dialog.exec()

            clicked = dialog.clickedButton()
            if clicked is minimize_button:
                if self._tray_icon is None or not self._tray_icon.isVisible():
                    event.ignore()
                    QMessageBox.warning(
                        self, "系统托盘不可用",
                        "当前系统没有可用的托盘区域，暂时无法隐藏到托盘。"
                    )
                    return
                event.ignore()
                self.hide()
                return
            if clicked is not exit_button:
                event.ignore()
                return

            self._allow_close = True

        # Never block the GUI thread waiting for an active model download.
        # Ask the worker to stop between network chunks, keep the .part file,
        # and retry closing after the worker has released its file handles.
        if (
            self._model_thread is not None
            and self._model_thread.isRunning()
            and self._model_worker is not None
            and self._model_worker.action == "install"
        ):
            self._close_after_model_thread = True
            self._model_worker.cancel()
            self.model_catalog_status.setText(
                "正在安全停止模型下载，已下载部分会保留以便下次续传…"
            )
            event.ignore()
            return

        if self._hotkey is not None:
            self._hotkey.close()
            self._hotkey = None
        if self._tray_icon is not None:
            self._tray_icon.hide()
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
