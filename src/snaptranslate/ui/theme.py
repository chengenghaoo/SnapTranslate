"""Centralized visual tokens and Fusion-compatible Qt stylesheet."""

from __future__ import annotations

TOKENS = {
    "page": "#F4F1EA",
    "sidebar": "#1B1F24",
    "sidebar_hover": "#262B32",
    "sidebar_active": "#2E343C",
    "surface": "#FFFEFB",
    "border": "#E3DDD0",
    "hairline": "#EEE9DF",
    "text": "#1D2127",
    "secondary": "#4B515A",
    "muted": "#666B73",
    "on_dark": "#E6E8EB",
    "on_dark_muted": "#8E959F",
    "accent": "#C2410C",
    "accent_hover": "#9A3412",
    "accent_pressed": "#7C2D12",
    "accent_soft": "#FBEBDD",
    "success": "#1F7A4D",
    "success_soft": "#E4F3EA",
    "danger": "#B42318",
    "danger_soft": "#FDECEA",
    "selection": "#F8D9C4",
    "disabled_bg": "#ECE8DF",
    "disabled_fg": "#737780",
}


def build_stylesheet(tokens: dict[str, str] | None = None) -> str:
    """Build the application stylesheet from the warm-paper design tokens."""
    t = {**TOKENS, **(tokens or {})}
    return f"""
    QMainWindow, #centralWidget, QStackedWidget, QWidget#page {{
        background: {t['page']};
        color: {t['text']};
        font-family: "Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI", "Yu Gothic UI";
        font-size: 10pt;
    }}
    QWidget {{ color: {t['text']}; }}
    QLabel {{ background: transparent; }}
    #sidebar {{
        background: {t['sidebar']};
        border: none;
    }}
    #brand {{ color: {t['on_dark']}; font-size: 15pt; font-weight: 700; }}
    #tagline {{ color: {t['on_dark_muted']}; font-size: 8pt; }}
    #sidebarStatusFill {{ background: {t['sidebar']}; border: 0; }}
    #navButton {{
        text-align: left;
        min-height: 40px;
        padding: 0 14px;
        border: 0;
        border-left: 3px solid transparent;
        border-radius: 8px;
        color: {t['on_dark']};
        background: transparent;
    }}
    #navButton:hover {{ background: {t['sidebar_hover']}; }}
    #navButton:checked {{
        background: {t['sidebar_active']};
        border-left: 3px solid {t['accent']};
        color: #FFFFFF;
        font-weight: 700;
    }}
    #localBadge {{
        color: {t['on_dark']};
        background: {t['sidebar_active']};
        border: 1px solid #3B424B;
        border-radius: 8px;
        padding: 10px 11px;
        font-size: 8.5pt;
    }}
    #pageTitle {{ font-size: 20pt; font-weight: 700; color: {t['text']}; }}
    #subtitle {{ color: {t['secondary']}; }}
    #panel {{
        background: {t['surface']};
        border: 1px solid {t['border']};
        border-radius: 10px;
    }}
    #panelTitle {{ font-size: 10pt; font-weight: 700; color: {t['text']}; }}
    #muted {{ color: {t['muted']}; font-size: 8.5pt; }}
    #statusHint {{ color: {t['secondary']}; padding: 5px 2px; }}
    QPlainTextEdit {{
        background: transparent;
        border: 0;
        border-radius: 0;
        padding: 9px;
        selection-background-color: {t['selection']};
        selection-color: {t['text']};
    }}
    QLineEdit, QComboBox {{
        background: {t['surface']};
        color: {t['text']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        padding: 7px 9px;
        min-height: 22px;
        selection-background-color: {t['selection']};
    }}
    QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{
        border: 1px solid {t['accent']};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 26px;
        border: 0;
    }}
    QComboBox QAbstractItemView {{
        background: {t['surface']};
        color: {t['text']};
        border: 1px solid {t['border']};
        selection-background-color: {t['accent_soft']};
        selection-color: {t['text']};
        outline: 0;
        padding: 4px;
    }}
    QPushButton {{
        background: {t['surface']};
        color: {t['text']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        padding: 8px 13px;
        min-height: 20px;
    }}
    QPushButton:hover {{ background: {t['accent_soft']}; border-color: #E8B99D; }}
    QPushButton:pressed {{ background: {t['selection']}; }}
    QPushButton:focus {{ border: 2px solid {t['accent']}; }}
    QPushButton:disabled {{
        background: {t['disabled_bg']};
        color: {t['disabled_fg']};
        border-color: {t['disabled_bg']};
    }}
    #primaryButton {{
        background: {t['accent']};
        color: #FFFFFF;
        border: 1px solid {t['accent']};
        font-weight: 700;
        padding: 9px 17px;
    }}
    #primaryButton:hover {{ background: {t['accent_hover']}; border-color: {t['accent_hover']}; }}
    #primaryButton:pressed {{ background: {t['accent_pressed']}; }}
    #primaryButton:disabled {{
        background: {t['disabled_bg']};
        color: {t['disabled_fg']};
        border-color: {t['disabled_bg']};
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: #C9C2B6;
        border-radius: 4px;
        min-height: 24px;
    }}
    QScrollBar::handle:vertical:hover {{ background: #AFA799; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    QToolTip {{
        background: {t['sidebar']};
        color: {t['on_dark']};
        border: 1px solid #3B424B;
        padding: 5px 7px;
    }}
    QStatusBar {{
        background: transparent;
        color: {t['muted']};
        font-size: 8.5pt;
        border: 0;
    }}
    QProgressBar {{
        background: {t['hairline']};
        border: 0;
        border-radius: 1px;
        max-height: 3px;
        text-align: center;
    }}
    QProgressBar::chunk {{ background: {t['accent']}; border-radius: 1px; }}
    #keycap {{
        background: {t['accent_soft']};
        color: {t['accent_pressed']};
        border: 1px solid #E8C7B2;
        border-radius: 4px;
        padding: 2px 5px;
        font-family: "Cascadia Mono", "Consolas";
        font-size: 7.5pt;
    }}
    #emptyState {{ color: {t['muted']}; font-size: 10pt; }}
    #charCount {{ color: {t['muted']}; font-size: 8.5pt; }}
    #swapButton {{
        background: {t['surface']};
        color: {t['secondary']};
        border: 1px solid {t['border']};
        border-radius: 16px;
        padding: 0;
        font-size: 14pt;
    }}
    #swapButton:hover {{ color: {t['accent']}; border-color: {t['accent']}; }}
    #swapButton:disabled {{ color: {t['disabled_fg']}; background: {t['disabled_bg']}; }}
    #statusPill {{
        background: {t['disabled_bg']};
        color: {t['muted']};
        border-radius: 11px;
        padding: 3px 10px;
        font-size: 8.5pt;
    }}
    #statusPill[status="processing"] {{ background: {t['accent_soft']}; color: {t['accent']}; }}
    #statusPill[status="success"] {{ background: {t['success_soft']}; color: {t['success']}; }}
    #statusPill[status="failed"] {{ background: {t['danger_soft']}; color: {t['danger']}; }}
    #pipelineStep {{ color: {t['muted']}; font-size: 8.5pt; }}
    #pipelineStep[status="running"] {{ color: {t['accent']}; font-weight: 700; }}
    #pipelineStep[status="done"] {{ color: {t['success']}; font-weight: 700; }}
    #pipelineStep[status="failed"] {{ color: {t['danger']}; font-weight: 700; }}
    QMessageBox {{ background: {t['page']}; }}
    QMessageBox QLabel {{ color: {t['text']}; background: transparent; }}
    """
