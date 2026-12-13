"""Main window: sidebar navigation and the six pages."""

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
from .pages.account_page import AccountPage
from .pages.campaign_page import CampaignPage
from .pages.connection_page import ConnectionPage
from .pages.contacts_page import ContactsPage
from .pages.dashboard import DashboardPage
from .pages.logs_page import LogsPage
from .pages.messaging_page import MessagingPage
from .widgets import Badge

NAV_ITEMS = [
    ("dashboard", "داشبورد", "▦"),
    ("connection", "اتصال بات", "⇄"),
    ("account", "حساب شخصی", "◍"),
    ("contacts", "مخاطبان", "☰"),
    ("messaging", "پیام‌ها", "✎"),
    ("campaign", "کمپین", "▶"),
    ("logs", "گزارش‌ها", "≡"),
]


class MainWindow(QMainWindow):
    """Holds the pages and shares the app context."""

    def __init__(self, ctx: AppContext):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(f"{APP_NAME} — فاز ۱: روبیکا")
        self.resize(1280, 820)
        self.setMinimumSize(1080, 700)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        self.pages: dict[str, QWidget] = {
            "dashboard": DashboardPage(ctx, self.navigate),
            "connection": ConnectionPage(ctx),
            "account": AccountPage(ctx),
            "contacts": ContactsPage(ctx),
            "messaging": MessagingPage(ctx, self._use_text_in_campaign),
            "campaign": CampaignPage(ctx),
            "logs": LogsPage(ctx),
        }
        for key, _label, _icon in NAV_ITEMS:
            self.stack.addWidget(self.pages[key])

        ctx.connection_changed.connect(self._on_connection_changed)
        ctx.account_changed.connect(self._on_connection_changed)
        ctx.contacts_changed.connect(self._refresh_current)
        ctx.campaign_finished.connect(lambda _run: self._refresh_current())

        self.navigate("dashboard")

    # ------------------------------------------------------------------ build
    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(236)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 22, 16, 18)
        layout.setSpacing(6)

        name = QLabel(APP_NAME)
        name.setObjectName("appName")
        phase = QLabel("فاز ۱ · روبیکا")
        phase.setObjectName("appPhase")
        layout.addWidget(name)
        layout.addWidget(phase)
        layout.addSpacing(18)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: dict[str, QPushButton] = {}
        for index, (key, label, icon) in enumerate(NAV_ITEMS):
            button = QPushButton(f"{icon}   {label}")
            button.setProperty("nav", True)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _=False, k=key: self.navigate(k))
            self._nav_group.addButton(button, index)
            self._nav_buttons[key] = button
            layout.addWidget(button)

        layout.addStretch(1)

        status_title = QLabel("وضعیت روبیکا")
        status_title.setObjectName("appPhase")
        layout.addWidget(status_title)
        chip_row = QHBoxLayout()
        self.status_badge = Badge("قطع", "danger")
        self.status_text = QLabel("اتصال برقرار نیست")
        self.status_text.setObjectName("muted")
        self.status_text.setWordWrap(True)
        chip_row.addWidget(self.status_badge)
        chip_row.addWidget(self.status_text, 1)
        layout.addLayout(chip_row)

        version_label = QLabel(f"نسخه {__version__}")
        version_label.setObjectName("appPhase")
        layout.addWidget(version_label)

        data_hint = QLabel(f"داده‌ها: {self.ctx.data_dir}")
        data_hint.setObjectName("appPhase")
        data_hint.setWordWrap(True)
        data_hint.setToolTip(str(self.ctx.data_dir))
        layout.addWidget(data_hint)
        return sidebar

    # -------------------------------------------------------------- navigation
    def navigate(self, key: str) -> None:
        if key not in self.pages:
            return
        self._nav_buttons[key].setChecked(True)
        self.stack.setCurrentWidget(self.pages[key])
        self._refresh_current()

    def _refresh_current(self) -> None:
        page = self.stack.currentWidget()
        refresh = getattr(page, "refresh", None)
        if callable(refresh):
            refresh()

    def _use_text_in_campaign(self, text: str) -> None:
        campaign = self.pages["campaign"]
        campaign.set_message(text)
        self.navigate("campaign")

    # ----------------------------------------------------------------- status
    def _on_connection_changed(self) -> None:
        bot_connected = self.ctx.connection.is_connected
        account_connected = self.ctx.account_mode
        connected = bot_connected or account_connected
        self.status_badge.setText("متصل" if connected else "قطع")
        self.status_badge.set_tone("success" if connected else "danger")
        if account_connected:
            title = str((self.ctx.account.status().get("account") or {}).get("title") or "")
            self.status_text.setText(f"حساب شخصی{(' · ' + title) if title else ''}")
        elif bot_connected:
            bot = self.ctx.connection.bot
            self.status_text.setText(bot.get("bot_title") or bot.get("username") or "بات متصل است")
        else:
            self.status_text.setText("اتصال برقرار نیست")
        self._refresh_current()

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        """Try the saved token after the window is visible."""
        self._on_connection_changed()
        self.pages["connection"].auto_connect()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        campaign = self.pages["campaign"]
        if hasattr(campaign, "is_running") and campaign.is_running():
            from .dialogs import confirm

            if not confirm(
                self,
                "کمپین در حال اجراست",
                "ارسال در حال انجام است. با بستن برنامه، ارسال متوقف می‌شود. بسته شود؟",
                ok_text="بستن",
            ):
                event.ignore()
                return
        campaign.shutdown()
        self.pages["connection"].shutdown()
        self.pages["account"].shutdown()
        event.accept()
