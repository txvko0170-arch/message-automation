"""Main window: a channel sidebar and the Rubika workspace."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__
from .context import AppContext
from .dialogs import confirm
from .pages.rubika_page import RubikaPage

# key, label, icon, available
CHANNELS = [
    ("rubika", "روبیکا", "◉", True),
    ("telegram", "تلگرام", "✈", False),
    ("whatsapp", "واتساپ", "✆", False),
]


class MainWindow(QMainWindow):
    """Holds the channel sidebar and the pages."""

    def __init__(self, ctx: AppContext):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(f"{APP_NAME} — روبیکا")
        self.resize(1320, 860)
        self.setMinimumSize(1080, 700)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        self.rubika_page = RubikaPage(ctx)
        self.stack.addWidget(self.rubika_page)
        self.stack.setCurrentWidget(self.rubika_page)

    # ---------------------------------------------------------------- sidebar
    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(210)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 20, 14, 16)
        layout.setSpacing(6)

        name = QLabel(APP_NAME)
        name.setObjectName("appName")
        subtitle = QLabel("مرکز پیام‌رسان‌ها")
        subtitle.setObjectName("appPhase")
        layout.addWidget(name)
        layout.addWidget(subtitle)
        layout.addSpacing(18)

        channels_caption = QLabel("کانال‌ها")
        channels_caption.setObjectName("appPhase")
        layout.addWidget(channels_caption)
        layout.addSpacing(4)

        self._channel_group = QButtonGroup(self)
        self._channel_group.setExclusive(True)
        for index, (key, label, icon, available) in enumerate(CHANNELS):
            button = QPushButton(f"{icon}   {label}")
            button.setProperty("nav", True)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            if available:
                button.setChecked(key == "rubika")
                button.clicked.connect(lambda _=False, k=key: self.open_channel(k))
            else:
                button.setEnabled(False)
                button.setToolTip("این کانال در نسخه‌های بعدی اضافه می‌شود.")
            self._channel_group.addButton(button, index)
            layout.addWidget(button)

        layout.addStretch(1)

        hint = QLabel(
            "مرورگر روبیکا داخل همین پنجره باز می‌شود. ورود را خودتان در صفحه انجام می‌دهید."
        )
        hint.setObjectName("appPhase")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        version = QLabel(f"نسخه {__version__}")
        version.setObjectName("appPhase")
        layout.addWidget(version)

        data_hint = QLabel(f"داده‌ها: {self.ctx.data_dir}")
        data_hint.setObjectName("appPhase")
        data_hint.setWordWrap(True)
        data_hint.setToolTip(str(self.ctx.data_dir))
        layout.addWidget(data_hint)
        return sidebar

    # ------------------------------------------------------------- navigation
    def open_channel(self, key: str) -> None:
        if key == "rubika":
            self.stack.setCurrentWidget(self.rubika_page)
            self.rubika_page.refresh()

    # -------------------------------------------------------------- lifecycle
    def closeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if self.rubika_page.automation.broadcast_tab.is_running():
            if not confirm(
                self,
                "ارسال در حال انجام است",
                "با بستن برنامه ارسال متوقف می‌شود. بسته شود؟",
                ok_text="بستن",
            ):
                event.ignore()
                return
        self.rubika_page.shutdown()
        event.accept()
