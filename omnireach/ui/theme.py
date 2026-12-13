"""Dark theme: colors, fonts and one Qt style sheet."""

from __future__ import annotations

COLORS = {
    "bg": "#0e1320",
    "surface": "#161c2c",
    "surface_alt": "#1c2436",
    "surface_high": "#222b40",
    "border": "#2a3448",
    "text": "#e9eef9",
    "muted": "#8f9bb3",
    "accent": "#4d7cfe",
    "accent_hover": "#6590ff",
    "accent_soft": "rgba(77, 124, 254, 0.16)",
    "success": "#2bd39a",
    "success_soft": "rgba(43, 211, 154, 0.16)",
    "warning": "#f4b45a",
    "warning_soft": "rgba(244, 180, 90, 0.16)",
    "danger": "#f2697d",
    "danger_soft": "rgba(242, 105, 125, 0.16)",
    "info": "#6fb6ff",
}

FONT_FAMILY = "Vazirmatn, Segoe UI, Tahoma, Noto Sans Arabic, DejaVu Sans"

TONE_COLORS = {
    "neutral": COLORS["muted"],
    "accent": COLORS["accent"],
    "success": COLORS["success"],
    "warning": COLORS["warning"],
    "danger": COLORS["danger"],
    "info": COLORS["info"],
}


def stylesheet() -> str:
    c = COLORS
    return f"""
    QWidget {{
        color: {c['text']};
        font-family: "{FONT_FAMILY}";
        font-size: 13px;
    }}
    QMainWindow, QDialog {{ background: {c['bg']}; }}

    /* ---------- sidebar ---------- */
    #sidebar {{
        background: #111726;
        border-left: 1px solid {c['border']};
    }}
    #appName {{ font-size: 20px; font-weight: 700; letter-spacing: 0.5px; }}
    #appPhase {{ color: {c['muted']}; font-size: 11px; }}
    QPushButton[nav="true"] {{
        text-align: right;
        padding: 11px 14px;
        border: none;
        border-radius: 10px;
        background: transparent;
        color: {c['muted']};
        font-size: 13px;
        font-weight: 500;
    }}
    QPushButton[nav="true"]:hover {{ background: {c['surface_alt']}; color: {c['text']}; }}
    QPushButton[nav="true"]:checked {{
        background: {c['accent_soft']};
        color: {c['text']};
        font-weight: 600;
    }}

    /* ---------- cards ---------- */
    #card {{
        background: {c['surface']};
        border: 1px solid {c['border']};
        border-radius: 14px;
    }}
    #cardTitle {{ font-size: 14px; font-weight: 600; }}
    #muted {{ color: {c['muted']}; }}
    #h1 {{ font-size: 24px; font-weight: 700; }}
    #h2 {{ font-size: 16px; font-weight: 600; }}
    #statValue {{ font-size: 26px; font-weight: 700; }}
    #statTitle {{ color: {c['muted']}; font-size: 12px; }}
    #statHint {{ color: {c['muted']}; font-size: 11px; }}

    #badge {{
        border-radius: 9px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 600;
    }}
    #notice {{
        background: {c['warning_soft']};
        border: 1px solid rgba(244, 180, 90, 0.35);
        border-radius: 10px;
        padding: 12px;
        color: {c['text']};
    }}
    #hint {{
        background: {c['surface_alt']};
        border: 1px solid {c['border']};
        border-radius: 10px;
        padding: 12px;
        color: {c['muted']};
    }}

    /* ---------- buttons ---------- */
    QPushButton {{
        background: {c['surface_alt']};
        border: 1px solid {c['border']};
        border-radius: 9px;
        padding: 8px 16px;
        min-height: 18px;
        font-weight: 500;
    }}
    QPushButton:hover {{ background: {c['surface_high']}; }}
    QPushButton:pressed {{ background: #1a2233; }}
    QPushButton:disabled {{ color: #5b6579; border-color: #232b3c; background: #151b29; }}
    QPushButton[class="primary"] {{
        background: {c['accent']};
        border: 1px solid {c['accent']};
        color: white;
        font-weight: 600;
    }}
    QPushButton[class="primary"]:hover {{ background: {c['accent_hover']}; }}
    QPushButton[class="primary"]:disabled {{
        background: #2a3a63; border-color: #2a3a63; color: #7f8aa3;
    }}
    QPushButton[class="danger"] {{
        background: {c['danger_soft']};
        border: 1px solid rgba(242, 105, 125, 0.45);
        color: {c['danger']};
    }}
    QPushButton[class="danger"]:hover {{ background: rgba(242, 105, 125, 0.26); }}
    QPushButton[class="ghost"] {{ background: transparent; }}

    /* ---------- inputs ---------- */
    QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background: {c['surface_alt']};
        border: 1px solid {c['border']};
        border-radius: 9px;
        padding: 8px 10px;
        selection-background-color: {c['accent']};
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus,
    QDoubleSpinBox:focus, QComboBox:focus {{ border: 1px solid {c['accent']}; }}
    QLineEdit:disabled, QPlainTextEdit:disabled {{ color: {c['muted']}; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{
        background: {c['surface_alt']};
        border: 1px solid {c['border']};
        selection-background-color: {c['accent']};
        outline: none;
    }}
    QSpinBox::up-button, QSpinBox::down-button,
    QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 16px; }}

    /* ---------- tables & lists ---------- */
    QTableWidget {{
        background: {c['surface']};
        alternate-background-color: {c['surface']};
        border: none;
        gridline-color: {c['border']};
        selection-background-color: {c['accent_soft']};
        selection-color: {c['text']};
    }}
    QTableCornerButton::section {{ background: {c['surface']}; border: none; }}
    QTableWidget::item {{ padding: 6px; border-bottom: 1px solid #202839; }}
    QHeaderView::section {{
        background: {c['surface']};
        color: {c['muted']};
        border: none;
        border-bottom: 1px solid {c['border']};
        padding: 8px 6px;
        font-weight: 600;
        font-size: 12px;
    }}
    QListWidget {{
        background: {c['surface_alt']};
        border: 1px solid {c['border']};
        border-radius: 9px;
        padding: 6px;
    }}
    QListWidget::item {{ padding: 7px; border-radius: 6px; }}
    QListWidget::item:selected {{ background: {c['accent_soft']}; }}

    /* ---------- misc ---------- */
    QProgressBar {{
        background: {c['surface_alt']};
        border: 1px solid {c['border']};
        border-radius: 8px;
        height: 12px;
        text-align: center;
        color: transparent;
    }}
    QProgressBar::chunk {{
        background: {c['accent']};
        border-radius: 7px;
    }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #313c54; border-radius: 5px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: #3d4a66; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; }}
    QScrollBar::handle:horizontal {{ background: #313c54; border-radius: 5px; min-width: 30px; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
    QCheckBox {{ spacing: 8px; }}
    QToolTip {{
        background: {c['surface_high']};
        color: {c['text']};
        border: 1px solid {c['border']};
        padding: 6px;
    }}
    QMenu {{ background: {c['surface_alt']}; border: 1px solid {c['border']}; }}
    QMenu::item:selected {{ background: {c['accent_soft']}; }}

    /* ---------- channel top bar ---------- */
    #topbar {{
        background: #131a29;
        border-bottom: 1px solid {c['border']};
    }}
    #channelName {{ font-size: 18px; font-weight: 700; }}
    #browserBar {{
        background: {c['surface']};
        border-bottom: 1px solid {c['border']};
    }}

    /* ---------- tabs ---------- */
    QTabWidget::pane {{
        border: 1px solid {c['border']};
        border-radius: 12px;
        background: {c['surface']};
        top: -1px;
    }}
    QTabBar::tab {{
        background: transparent;
        color: {c['muted']};
        padding: 9px 18px;
        margin-left: 4px;
        border: 1px solid transparent;
        border-top-left-radius: 9px;
        border-top-right-radius: 9px;
        font-weight: 500;
    }}
    QTabBar::tab:hover {{ color: {c['text']}; background: {c['surface_alt']}; }}
    QTabBar::tab:selected {{
        color: {c['text']};
        background: {c['surface']};
        border: 1px solid {c['border']};
        border-bottom-color: {c['surface']};
        font-weight: 600;
    }}
    """
