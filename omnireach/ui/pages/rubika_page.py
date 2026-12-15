"""Rubika channel: account bar on top, embedded page below.

The top bar holds the phone number the user works with, the account title
and a live status from the page.  The gear button opens the automation
tools without leaving the channel.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...core.phone import normalize_phone
from ...core.workflow import ACTION_LABELS
from ..context import AppContext
from ..rubika_browser import RubikaBrowser
from ..theme import COLORS
from ..widgets import Badge, make_button
from .automation_page import AutomationPage

PROBE_INTERVAL_MS = 5000


class RubikaPage(QWidget):
    """One channel: the Rubika web app plus its automation tools."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.browser = RubikaBrowser(ctx.data_dir)
        self.automation = AutomationPage(ctx, self.browser)
        self._pick_step_id: str | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_top_bar())

        self.stack = QStackedWidget()
        self.stack.addWidget(self.browser)
        self.stack.addWidget(self.automation)
        layout.addWidget(self.stack, 1)

        self.automation.browser_requested.connect(self.open_browser)
        self.automation.pick_requested.connect(self._start_pick)
        self.browser.pick_finished.connect(self._pick_done)
        self.browser.log.connect(self._on_browser_log)
        self.browser.load_state.connect(self._on_load_state)
        self.browser.progress.connect(self._on_progress)
        self.browser.address.connect(self._on_address)

        self._probe_timer = QTimer(self)
        self._probe_timer.setInterval(PROBE_INTERVAL_MS)
        self._probe_timer.timeout.connect(self.probe)
        self._probe_timer.start()

        self._load_account()

    # ---------------------------------------------------------------- top bar
    def _build_top_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("topbar")
        outer = QVBoxLayout(bar)
        outer.setContentsMargins(18, 10, 18, 10)
        outer.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(10)
        name = QLabel("روبیکا")
        name.setObjectName("channelName")
        self.login_badge = Badge("وارد نشده", "neutral")
        self.page_label = QLabel("صفحه: در حال باز شدن…")
        self.page_label.setObjectName("muted")
        self.channels_label = QLabel("گفتگوها: —")
        self.channels_label.setObjectName("muted")
        self.gear_button = make_button("⚙  اتوماسیون", "primary", "لیست شماره‌ها، دسته‌بندی و ارسال گروهی")
        self.gear_button.clicked.connect(self.open_automation)
        self.back_button = make_button("بازگشت به روبیکا", "ghost")
        self.back_button.clicked.connect(self.open_browser)
        self.back_button.hide()

        head.addWidget(name)
        head.addWidget(self.login_badge)
        head.addSpacing(14)
        head.addWidget(self.page_label)
        head.addSpacing(10)
        head.addWidget(self.channels_label)
        head.addStretch(1)
        head.addWidget(self.back_button)
        head.addWidget(self.gear_button)
        outer.addLayout(head)

        row = QHBoxLayout()
        row.setSpacing(8)
        phone_caption = QLabel("شماره حساب کاری:")
        phone_caption.setObjectName("muted")
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("09121234567")
        self.phone_input.setFixedWidth(170)
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("عنوان این حساب، مثلاً: پشتیبانی فروش")
        save_button = make_button("ذخیره")
        save_button.clicked.connect(self._save_account)
        self.account_status = QLabel("")
        self.account_status.setObjectName("muted")

        row.addWidget(phone_caption)
        row.addWidget(self.phone_input)
        row.addWidget(self.title_input, 1)
        row.addWidget(save_button)
        row.addWidget(self.account_status, 1)
        outer.addLayout(row)
        return bar

    # ---------------------------------------------------------------- account
    def _load_account(self) -> None:
        self.phone_input.setText(self.ctx.account_phone)
        self.title_input.setText(self.ctx.account_title)
        if self.ctx.account_phone:
            self.account_status.setText("شماره ذخیره شده است.")
        else:
            self.account_status.setText("شماره‌ای ذخیره نشده است.")

    def _save_account(self) -> None:
        raw = self.phone_input.text().strip()
        phone = normalize_phone(raw) if raw else ""
        if raw and not phone:
            self._account_message("شماره معتبر نیست. نمونه: 09121234567", "danger")
            return
        self.phone_input.setText(phone)
        self.ctx.save_account(phone, self.title_input.text().strip())
        self._account_message("ذخیره شد.", "success")

    def _account_message(self, text: str, tone: str) -> None:
        self.account_status.setText(text)
        self.account_status.setStyleSheet(f"color: {COLORS.get(tone, COLORS['muted'])};")

    # ------------------------------------------------------------------- views
    def open_automation(self) -> None:
        self.automation.refresh()
        self.stack.setCurrentWidget(self.automation)
        self.gear_button.hide()
        self.back_button.show()

    def open_browser(self) -> None:
        self.stack.setCurrentWidget(self.browser)
        self.back_button.hide()
        self.gear_button.show()

    # ------------------------------------------------------- pick an element
    def _start_pick(self, step_id: str) -> None:
        """Go to the Rubika page and turn on Select/Inspect for one step."""
        if not self.browser.available:
            self.automation.workflow_tab.pick_cancelled(
                step_id, "مرورگر داخلی روبیکا در دسترس نیست."
            )
            return
        self._pick_step_id = step_id
        self.open_browser()
        self.browser.start_pick()

    def _pick_done(self, data: dict) -> None:
        step_id = self._pick_step_id
        self._pick_step_id = None
        result = data or {}
        selector = str(result.get("selector") or "").strip()
        action = str(result.get("action") or "").strip()
        detail = str(result.get("detail") or "").strip()
        if step_id:
            self.open_automation()
            self.automation.tabs.setCurrentWidget(self.automation.workflow_tab)
            if selector:
                self.automation.workflow_tab.apply_pick(step_id, selector, action)
            else:
                self.automation.workflow_tab.pick_cancelled(
                    step_id, detail or "انتخاب المان لغو شد."
                )
            return
        if selector:
            QApplication.clipboard().setText(selector)
            label = ACTION_LABELS.get(action, action)
            self.ctx.log.log(
                "INFO", "انتخابگر CSS از صفحه گرفته شد", selector=selector, action=action
            )
            text = f"انتخابگر CSS (در کلیپ‌بورد کپی شد): {selector}"
            if label:
                text += f" — اکشن: {label}"
            self.page_label.setText(text)

    # ------------------------------------------------------------------ status
    def probe(self) -> None:
        if not self.browser.available:
            self.login_badge.setText("بدون نمایشگر")
            self.login_badge.set_tone("danger")
            return
        self.browser.probe(self._on_probe)

    def _on_probe(self, data: dict | None) -> None:
        if not data:
            self.login_badge.setText("در حال بارگذاری")
            self.login_badge.set_tone("neutral")
            return
        if data.get("composer"):
            self.login_badge.setText("وارد شده")
            self.login_badge.set_tone("success")
        else:
            self.login_badge.setText("ورود لازم است")
            self.login_badge.set_tone("warning")
        title = str(data.get("title") or "").strip()
        url = str(data.get("url") or "").strip()
        self.page_label.setText(f"صفحه: {title or url or '—'}")
        chats = data.get("chats")
        if isinstance(chats, int) and chats >= 0:
            self.channels_label.setText(f"گفتگوها: {chats}")

    def _on_load_state(self, ok: bool) -> None:
        if ok:
            QTimer.singleShot(1200, self.probe)
        else:
            self.login_badge.setText("خطای بارگذاری")
            self.login_badge.set_tone("danger")

    def _on_progress(self, value: int) -> None:
        if value < 100:
            self.page_label.setText(f"صفحه: در حال بارگذاری {value}٪")

    def _on_address(self, url: str) -> None:
        if url:
            self.page_label.setText(f"صفحه: {url}")

    def _on_browser_log(self, message: str) -> None:
        self.ctx.log.log("INFO", message)

    # --------------------------------------------------------------- lifecycle
    def refresh(self) -> None:
        self.probe()

    def shutdown(self) -> None:
        self._probe_timer.stop()
        self.automation.shutdown()
        self.browser.shutdown()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.shutdown()
        event.accept()
