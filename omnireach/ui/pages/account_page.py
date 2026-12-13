"""Personal account page: browser login, account content and test send."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.account import chromium_status
from ...core.phone import normalize_phone
from ..context import AppContext
from ..dialogs import confirm, show_error, show_info
from ..widgets import Badge, Card, hint_label, make_button, make_table, notice_label, page_header
from ..workers import AccountActionWorker, BrowserSetupWorker

STATE_TEXT = {
    "idle": "قطع",
    "starting": "در حال باز کردن مرورگر",
    "waiting_login": "در انتظار ورود",
    "working": "در حال کار",
    "logged_in": "وارد شده",
    "error": "خطا",
}


class AccountPage(QWidget):
    """Lets the user log in to their own account and use it for campaigns."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self._worker = None
        self._rows: tuple = ()
        self._last_state = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(
            page_header(
                "حساب شخصی روبیکا",
                "ورود با شماره تلفن و کد پیامک، در پنجره مرورگر خودتان",
            )
        )

        grid = QGridLayout()
        grid.setSpacing(14)

        # ------------------------------------------------------------- login
        login_card = Card("ورود به حساب")
        login_card.body.addWidget(QLabel("شماره تلفن کاری"))
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("09121234567")
        self.phone_input.setMinimumHeight(38)
        login_card.body.addWidget(self.phone_input)

        login_buttons = QHBoxLayout()
        login_buttons.setSpacing(8)
        self.login_button = make_button("باز کردن مرورگر و شروع ورود", "primary")
        self.login_button.clicked.connect(self._on_login)
        self.confirm_button = make_button("ورود را کامل کردم")
        self.confirm_button.clicked.connect(self._on_confirm)
        self.logout_button = make_button("خروج از حساب", "danger")
        self.logout_button.clicked.connect(self._on_logout)
        for button in (self.login_button, self.confirm_button, self.logout_button):
            login_buttons.addWidget(button)
        login_buttons.addStretch(1)
        login_card.body.addLayout(login_buttons)

        login_card.body.addWidget(
            hint_label(
                "کد ورود را در همان پنجره مرورگر وارد کنید. برنامه کد و رمز را نمی‌بیند و ذخیره نمی‌کند؛ "
                "فقط نشست مرورگر می‌ماند. اگر برنامه ورود را تشخیص نداد، «ورود را کامل کردم» را بزنید."
            )
        )
        grid.addWidget(login_card, 0, 0)

        # ------------------------------------------------------------ status
        status_card = Card("وضعیت حساب")
        state_row = QHBoxLayout()
        state_row.addWidget(QLabel("وضعیت:"))
        self.state_badge = Badge("قطع", "danger")
        state_row.addWidget(self.state_badge)
        state_row.addStretch(1)
        status_card.body.addLayout(state_row)

        self.status_line = QLabel("حساب شخصی وارد نشده است.")
        self.status_line.setWordWrap(True)
        self.status_line.setObjectName("muted")
        status_card.body.addWidget(self.status_line)

        self.account_line = QLabel("—")
        self.account_line.setWordWrap(True)
        self.account_line.setTextInteractionFlags(Qt.TextSelectableByMouse)
        status_card.body.addWidget(self.account_line)

        status_card.body.addWidget(
            notice_label(
                "این روش با مرورگر کار می‌کند، نه با API رسمی روبیکا. روبیکا آن را جزو روش‌های رسمی "
                "نمی‌داند و ممکن است حساب را محدود کند. برنامه فاصله پیام‌ها را کم نمی‌کند و "
                "برای هر ارسال، مثل یک انسان، متن را تایپ می‌کند."
            )
        )
        grid.addWidget(status_card, 0, 1)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        layout.addLayout(grid)

        # ------------------------------------------------------------- chats
        chats = Card("محتوای حساب", "فهرست گفتگوها")
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.refresh_button = make_button("به‌روزرسانی فهرست")
        self.refresh_button.clicked.connect(self._on_refresh_chats)
        toolbar.addWidget(self.refresh_button)
        toolbar.addStretch(1)
        chats.body.addLayout(toolbar)
        self.chats_table = make_table(["گفتگو", "آخرین پیام"], stretch_column=1)
        chats.body.addWidget(self.chats_table)
        layout.addWidget(chats, 1)

        # ------------------------------------------------------------- tools
        tools = Card("ابزار", "ارسال آزمایشی و تعمیر انتخابگرها")
        tool_row = QHBoxLayout()
        tool_row.setSpacing(8)
        self.install_button = make_button("نصب پیش‌نیاز مرورگر")
        self.install_button.clicked.connect(self._on_install)
        self.snapshot_button = make_button("ذخیره ساختار صفحه")
        self.snapshot_button.setToolTip(
            "اگر روبیکا ظاهر سایت را عوض کند، ساختار صفحه را در فایل JSON ذخیره می‌کند: "
            f"{self.ctx.account.selectors_path}"
        )
        self.snapshot_button.clicked.connect(self._on_snapshot)
        self.target_input = QLineEdit()
        self.target_input.setPlaceholderText("شماره یا نام مخاطب آزمایشی")
        self.target_input.setMinimumWidth(200)
        self.test_editor = QPlainTextEdit()
        self.test_editor.setPlaceholderText("متن پیام آزمایشی…")
        self.test_editor.setFixedHeight(64)
        self.test_button = make_button("ارسال آزمایشی", "primary")
        self.test_button.clicked.connect(self._on_test_send)
        tool_row.addWidget(self.install_button)
        tool_row.addWidget(self.snapshot_button)
        tool_row.addWidget(self.target_input, 1)
        tool_row.addWidget(self.test_editor, 2)
        tool_row.addWidget(self.test_button)
        tools.body.addLayout(tool_row)
        layout.addWidget(tools)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._poll)
        self._timer.start()
        self._poll()

    # ---------------------------------------------------------------- status
    def _poll(self) -> None:
        status = self.ctx.account.status()
        state = str(status.get("state") or "idle")
        logged_in = self.ctx.account.is_logged_in
        tone = "success" if logged_in else ("warning" if state in ("waiting_login", "working", "starting") else "danger")
        if state == "error":
            tone = "danger"
        self.state_badge.setText(STATE_TEXT.get(state, state))
        self.state_badge.set_tone(tone)

        message = str(status.get("message") or "")
        error = str(status.get("last_error") or "")
        if error and state != "error":
            message = f"{message} · آخرین خطا: {error}"
        self.status_line.setText(message or "—")

        account = status.get("account") or {}
        title = account.get("title") or ""
        self.account_line.setText(f"پنجره حساب: {title}" if title else "—")

        self.login_button.setEnabled(not logged_in)
        self.logout_button.setEnabled(logged_in)
        self.refresh_button.setEnabled(logged_in)
        self.test_button.setEnabled(logged_in)
        self.snapshot_button.setEnabled(logged_in)
        self.phone_input.setEnabled(not logged_in)

        chats = tuple(
            (str(row.get("name", "")), str(row.get("preview", "")))
            for row in (status.get("chats") or [])
        )
        if chats != self._rows:
            self._rows = chats
            self.chats_table.setRowCount(0)
            for name, preview in chats:
                row = self.chats_table.rowCount()
                self.chats_table.insertRow(row)
                for column, value in enumerate((name, preview)):
                    item = QTableWidgetItem(value)
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self.chats_table.setItem(row, column, item)

        current = "logged_in" if logged_in else state
        if logged_in and self._last_state != "logged_in":
            self._last_state = current
            self.ctx.account_changed.emit()
        self._last_state = current

    # --------------------------------------------------------------- actions
    def _on_login(self) -> None:
        phone = normalize_phone(self.phone_input.text())
        if not phone:
            show_error(self, "شماره نامعتبر", "یک شماره موبایل معتبر وارد کنید. نمونه: 09121234567")
            self.phone_input.setFocus()
            return
        self.phone_input.setText(phone)
        self.ctx.account.begin_login(phone)
        self.status_line.setText("در حال باز کردن مرورگر…")
        self._poll()

    def _on_confirm(self) -> None:
        self.ctx.account.confirm_login()
        self.status_line.setText("ورود به‌صورت دستی تأیید شد.")
        self._poll()

    def _on_logout(self) -> None:
        if not confirm(
            self,
            "خروج از حساب",
            "از حساب شخصی خارج شوید؟ نشست مرورگر بسته می‌شود و برای ارسال باید دوباره وارد شوید.",
            ok_text="خروج",
        ):
            return
        self.ctx.account.submit("logout")
        self._poll()
        self.ctx.account_changed.emit()

    def _on_refresh_chats(self) -> None:
        if not self.ctx.account.is_logged_in:
            show_info(self, "ورود لازم است", "ابتدا وارد حساب شخصی شوید.")
            return
        self.ctx.account.request_chats()
        self.status_line.setText("در حال خواندن فهرست گفتگوها…")

    def _on_install(self) -> None:
        installed, message = chromium_status()
        if installed:
            show_info(self, "مرورگر آماده است", message)
            return
        self.install_button.setEnabled(False)
        self.status_line.setText("در حال نصب مرورگر…")
        worker = BrowserSetupWorker(self)
        worker.progress.connect(lambda text: self.status_line.setText(text))
        worker.succeeded.connect(self._on_install_done)
        worker.failed.connect(self._on_install_failed)
        self._worker = worker
        worker.start()

    def _on_install_done(self, _output: str) -> None:
        self.install_button.setEnabled(True)
        self.status_line.setText("مرورگر نصب شد.")
        show_info(self, "آماده است", "مرورگر Chromium نصب شد. اکنون می‌توانید وارد حساب شوید.")

    def _on_install_failed(self, message: str) -> None:
        self.install_button.setEnabled(True)
        self.status_line.setText(message)
        show_error(self, "نصب مرورگر ناموفق", message)

    def _on_snapshot(self) -> None:
        self._run_action(lambda: self.ctx.account.snapshot(), self._on_snapshot_done)

    def _on_snapshot_done(self, result) -> None:
        path = (result or {}).get("path", "")
        show_info(self, "ساختار صفحه ذخیره شد", f"فایل ساخته شد:\n{path}")

    def _on_test_send(self) -> None:
        target = self.target_input.text().strip()
        text = self.test_editor.toPlainText().strip()
        if not target or not text:
            show_error(self, "ورودی ناقص", "مقصد و متن پیام آزمایشی را وارد کنید.")
            return
        phone = normalize_phone(target)
        self._run_action(
            lambda: self.ctx.account.send(phone or target, text),
            lambda message_id: show_info(
                self, "ارسال شد", f"پیام آزمایشی از حساب شما ارسال شد.\nشناسه: {message_id}"
            ),
        )

    def _run_action(self, action, on_success) -> None:
        if self._worker is not None and self._worker.isRunning():
            show_error(self, "در حال اجرا", "یک عملیات دیگر در جریان است. کمی صبر کنید.")
            return
        self.status_line.setText("در حال اجرا…")
        worker = AccountActionWorker(action)
        worker.succeeded.connect(lambda result: (on_success(result), self._poll()))
        worker.failed.connect(lambda message: (self.status_line.setText(message), show_error(self, "خطا", message)))
        self._worker = worker
        worker.start()

    # ------------------------------------------------------------------ view
    def refresh(self) -> None:
        self._poll()

    def shutdown(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.wait(3000)
        self.ctx.account.close()
