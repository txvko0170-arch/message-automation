"""Connection page: token entry, authentication and connection status."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from ...core.security import mask_token
from ..context import AppContext
from ..dialogs import confirm, show_error
from ..widgets import Badge, Card, hint_label, make_button, notice_label, page_header
from ..workers import ConnectWorker


class ConnectionPage(QWidget):
    """The only place where authentication happens."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self._worker: ConnectWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)
        layout.addWidget(page_header("اتصال به روبیکا", "احراز هویت با توکن رسمی بات (Bot API)"))

        grid = QGridLayout()
        grid.setSpacing(14)

        # ------------------------------------------------------------- auth
        auth = Card("احراز هویت")
        token_label = QLabel("توکن بات")
        token_label.setObjectName("muted")
        auth.body.addWidget(token_label)

        self.token_input = QLineEdit()
        self.token_input.setEchoMode(QLineEdit.Password)
        self.token_input.setPlaceholderText("توکن دریافتی از BotFather را اینجا وارد کنید")
        self.token_input.setMinimumHeight(38)
        self.token_input.returnPressed.connect(self._on_connect)
        auth.body.addWidget(self.token_input)

        show_row = QHBoxLayout()
        self.show_token = QCheckBox("نمایش توکن")
        self.show_token.toggled.connect(
            lambda checked: self.token_input.setEchoMode(
                QLineEdit.Normal if checked else QLineEdit.Password
            )
        )
        show_row.addWidget(self.show_token)
        show_row.addStretch(1)
        self.saved_label = QLabel("")
        self.saved_label.setObjectName("muted")
        show_row.addWidget(self.saved_label)
        auth.body.addLayout(show_row)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.connect_button = make_button("اتصال", "primary")
        self.connect_button.clicked.connect(self._on_connect)
        self.disconnect_button = make_button("قطع اتصال")
        self.disconnect_button.clicked.connect(self._on_disconnect)
        self.forget_button = make_button("حذف توکن ذخیره‌شده", "danger")
        self.forget_button.clicked.connect(self._on_forget)
        buttons.addWidget(self.connect_button)
        buttons.addWidget(self.disconnect_button)
        buttons.addWidget(self.forget_button)
        buttons.addStretch(1)
        auth.body.addLayout(buttons)

        self.status_line = QLabel("")
        self.status_line.setWordWrap(True)
        auth.body.addWidget(self.status_line)
        auth.body.addWidget(
            hint_label(
                "توکن فقط روی همین دستگاه و به‌صورت رمزنگاری‌شده ذخیره می‌شود. "
                "توکن را در پیام، فایل یا سورس کد قرار ندهید."
            )
        )
        grid.addWidget(auth, 0, 0)

        # ----------------------------------------------------------- status
        status = Card("وضعیت اتصال")
        state_row = QHBoxLayout()
        state_row.addWidget(QLabel("وضعیت:"))
        self.state_badge = Badge("قطع", "danger")
        state_row.addWidget(self.state_badge)
        state_row.addStretch(1)
        status.body.addLayout(state_row)

        self.bot_title = self._info_row(status, "نام بات")
        self.bot_username = self._info_row(status, "نام کاربری")
        self.bot_id = self._info_row(status, "شناسه بات")
        self.bot_share = self._info_row(status, "لینک دعوت")
        status.body.addStretch(1)
        grid.addWidget(status, 0, 1)

        # ------------------------------------------------------- limitation
        limit_card = Card("محدودیت روش رسمی")
        limit_card.body.addWidget(
            notice_label(
                "روش رسمی روبیکا (Bot API) فقط با «شناسه چت» پیام می‌فرستد و شماره تلفن را به چت تبدیل "
                "نمی‌کند. بنابراین مخاطب باید یک بار بات شما را در روبیکا استارت کند؛ سپس شناسه چت او "
                "در فهرست مخاطبان ثبت می‌شود. این برنامه از روش‌های غیررسمی و حساب کاربری استفاده نمی‌کند."
            )
        )
        limit_card.body.addWidget(
            hint_label(
                "مراحل ساخت بات:\n"
                "۱. در روبیکا به BotFather@ پیام بدهید.\n"
                "۲. یک بات بسازید و توکن را کپی کنید.\n"
                "۳. توکن را اینجا وارد کنید و «اتصال» را بزنید.\n"
                "۴. لینک دعوت بات را برای مخاطبان بفرستید تا بات را استارت کنند.\n"
                "۵. شناسه چت هر مخاطب را در صفحه «مخاطبان» ثبت کنید."
            )
        )
        layout.addLayout(grid, 1)
        layout.addWidget(limit_card)

    @staticmethod
    def _info_row(card: Card, label_text: str) -> QLabel:
        row = QHBoxLayout()
        label = QLabel(f"{label_text}:")
        label.setObjectName("muted")
        label.setMinimumWidth(80)
        value = QLabel("—")
        value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        value.setWordWrap(True)
        row.addWidget(label)
        row.addWidget(value, 1)
        card.body.addLayout(row)
        return value

    # -------------------------------------------------------------- actions
    def _set_busy(self, busy: bool) -> None:
        self.connect_button.setEnabled(not busy)
        self.connect_button.setText("در حال اتصال…" if busy else "اتصال")
        self.token_input.setEnabled(not busy)
        self.disconnect_button.setEnabled(not busy and self.ctx.connection.is_connected)

    def _on_connect(self) -> None:
        token = self.token_input.text().strip()
        if not token:
            self.status_line.setText("توکن بات را وارد کنید.")
            self.token_input.setFocus()
            return
        self._set_busy(True)
        self.status_line.setText("در حال بررسی توکن با سرور روبیکا…")
        self._worker = ConnectWorker(self.ctx, token=token)
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.finished.connect(lambda: self._set_busy(False))
        self._worker.start()

    def _on_success(self, _bot: dict) -> None:
        self.status_line.setText("اتصال برقرار شد.")
        self.token_input.clear()
        self.refresh()
        self.ctx.connection_changed.emit()

    def _on_failure(self, message: str) -> None:
        self.status_line.setText(message)
        self.refresh()
        show_error(self, "اتصال ناموفق", message)

    def _on_disconnect(self) -> None:
        self.ctx.connection.disconnect()
        self.refresh()
        self.ctx.connection_changed.emit()

    def _on_forget(self) -> None:
        if not confirm(
            self,
            "حذف توکن",
            "توکن ذخیره‌شده روی این دستگاه حذف شود؟ برای ارسال مجدد باید دوباره آن را وارد کنید.",
            ok_text="حذف کن",
        ):
            return
        self.ctx.connection.disconnect(forget_token=True)
        self.token_input.clear()
        self.refresh()
        self.ctx.connection_changed.emit()

    # ----------------------------------------------------------------- view
    def refresh(self) -> None:
        manager = self.ctx.connection
        connected = manager.is_connected
        self.state_badge.setText("متصل" if connected else "قطع")
        self.state_badge.set_tone("success" if connected else "danger")

        bot = manager.bot
        self.bot_title.setText(bot.get("bot_title") or "—")
        username = bot.get("username") or ""
        self.bot_username.setText(f"@{username}" if username else "—")
        self.bot_id.setText(str(bot.get("bot_id") or "—"))
        self.bot_share.setText(bot.get("share_url") or "—")

        if manager.has_saved_token:
            self.saved_label.setText(f"توکن ذخیره‌شده: {mask_token(manager.token or self.ctx.secrets.load())}")
            self.forget_button.setEnabled(True)
        else:
            self.saved_label.setText("توکن ذخیره نشده است")
            self.forget_button.setEnabled(False)

        self.disconnect_button.setEnabled(connected)
        self.connect_button.setEnabled(self._worker is None or not self._worker.isRunning())
        self.token_input.setPlaceholderText(
            "توکن ذخیره شده است؛ برای اتصال مجدد «اتصال» را بزنید"
            if manager.has_saved_token
            else "توکن دریافتی از BotFather را اینجا وارد کنید"
        )

    def auto_connect(self) -> None:
        """Silently try the saved token when the app starts."""
        if not self.ctx.connection.has_saved_token or self.ctx.connection.is_connected:
            return
        self._worker = ConnectWorker(self.ctx, token=None, remember=False)
        self._worker.succeeded.connect(lambda _bot: self._after_auto_connect())
        self._worker.failed.connect(lambda _msg: self._after_auto_connect())
        self._worker.start()

    def _after_auto_connect(self) -> None:
        self.refresh()
        self.ctx.connection_changed.emit()

    def shutdown(self) -> None:
        """Stop a running connect worker before the app closes."""
        if self._worker and self._worker.isRunning():
            self._worker.wait(3000)
