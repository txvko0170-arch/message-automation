"""Small reusable widgets used by every page."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from .theme import TONE_COLORS


def make_button(text: str, kind: str = "", tooltip: str = "") -> QPushButton:
    """Button with an optional style class (``primary``, ``danger``, ``ghost``)."""
    button = QPushButton(text)
    if kind:
        button.setProperty("class", kind)
    button.setCursor(Qt.PointingHandCursor)
    if tooltip:
        button.setToolTip(tooltip)
    return button


class Card(QFrame):
    """Rounded panel with an optional title row."""

    def __init__(self, title: str = "", subtitle: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(18, 16, 18, 16)
        self.body.setSpacing(10)
        if title:
            header = QHBoxLayout()
            header.setSpacing(8)
            label = QLabel(title)
            label.setObjectName("cardTitle")
            header.addWidget(label)
            if subtitle:
                sub = QLabel(subtitle)
                sub.setObjectName("muted")
                header.addWidget(sub)
            header.addStretch(1)
            self.header = header
            self.body.addLayout(header)


class StatCard(QFrame):
    """Number plus caption, used on the dashboard."""

    def __init__(self, title: str, value: str = "—", hint: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(4)

        self._title = QLabel(title)
        self._title.setObjectName("statTitle")
        self._value = QLabel(value)
        self._value.setObjectName("statValue")
        self._hint = QLabel(hint)
        self._hint.setObjectName("statHint")
        self._hint.setWordWrap(True)

        layout.addWidget(self._title)
        layout.addWidget(self._value)
        layout.addWidget(self._hint)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

    def set_value(self, value: str, hint: str = "", tone: str = "neutral") -> None:
        self._value.setText(value)
        self._value.setStyleSheet(f"color: {TONE_COLORS.get(tone, TONE_COLORS['neutral'])};")
        if hint:
            self._hint.setText(hint)


class Badge(QLabel):
    """Colored status chip."""

    def __init__(self, text: str = "", tone: str = "neutral", parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setObjectName("badge")
        self.setAlignment(Qt.AlignCenter)
        self.set_tone(tone)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

    def set_tone(self, tone: str) -> None:
        color = TONE_COLORS.get(tone, TONE_COLORS["neutral"])
        backgrounds = {
            "success": "rgba(43, 211, 154, 0.14)",
            "danger": "rgba(242, 105, 125, 0.14)",
            "warning": "rgba(244, 180, 90, 0.14)",
            "accent": "rgba(77, 124, 254, 0.14)",
            "info": "rgba(111, 182, 255, 0.14)",
            "neutral": "rgba(143, 155, 179, 0.12)",
        }
        self.setStyleSheet(
            f"color: {color}; background: {backgrounds.get(tone, backgrounds['neutral'])};"
            f"border: 1px solid {color}33; border-radius: 9px; padding: 3px 10px;"
            "font-size: 11px; font-weight: 600;"
        )


def page_header(title: str, description: str = "") -> QWidget:
    """Big page title with an optional one-line description."""
    wrapper = QWidget()
    layout = QVBoxLayout(wrapper)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)
    heading = QLabel(title)
    heading.setObjectName("h1")
    layout.addWidget(heading)
    if description:
        sub = QLabel(description)
        sub.setObjectName("muted")
        sub.setWordWrap(True)
        layout.addWidget(sub)
    return wrapper


def make_table(headers: list[str], stretch_column: int | None = None) -> QTableWidget:
    """Read-only table with hidden row numbers and full-row selection."""
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.setShowGrid(False)
    table.setAlternatingRowColors(False)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setWordWrap(False)
    table.verticalHeader().setDefaultSectionSize(38)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeToContents)
    if stretch_column is not None:
        header.setSectionResizeMode(stretch_column, QHeaderView.Stretch)
    table.setFocusPolicy(Qt.NoFocus)
    return table


def hint_label(text: str) -> QLabel:
    """Multi-line hint box with a softer background."""
    label = QLabel(text)
    label.setObjectName("hint")
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return label


def notice_label(text: str) -> QLabel:
    """Warning box for important limitations."""
    label = QLabel(text)
    label.setObjectName("notice")
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return label
