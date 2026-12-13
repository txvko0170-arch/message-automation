"""Dashboard: connection state, counters and recent activity."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..context import AppContext
from ..formatting import LEVEL_TEXT, format_clock
from ..theme import TONE_COLORS
from ..widgets import Badge, Card, StatCard, make_button, make_table, page_header


class DashboardPage(QWidget):
    """Summary view; reads services only."""

    def __init__(self, ctx: AppContext, navigate: Callable[[str], None], parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self._navigate = navigate

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)
        layout.addWidget(page_header("داشبورد", "وضعیت اتصال و آمار ارسال پیام‌ها"))

        stats_row = QGridLayout()
        stats_row.setSpacing(14)
        self.connection_card = StatCard("وضعیت اتصال", "قطع", "روبیکا")
        self.contacts_card = StatCard("مخاطبان", "0", "در فهرست")
        self.reachable_card = StatCard("آماده دریافت", "0", "رضایت + شناسه چت")
        self.sent_card = StatCard("ارسال موفق امروز", "0", "—")
        self.failed_card = StatCard("ناموفق امروز", "0", "—")
        for index, card in enumerate(
            (
                self.connection_card,
                self.contacts_card,
                self.reachable_card,
                self.sent_card,
                self.failed_card,
            )
        ):
            stats_row.addWidget(card, 0, index)
        layout.addLayout(stats_row)

        body = QHBoxLayout()
        body.setSpacing(14)

        activity = Card("آخرین فعالیت‌ها", "آخرین رخدادهای ارسال")
        self.activity_table = make_table(["زمان", "شماره", "نتیجه", "جزئیات"], stretch_column=3)
        activity.body.addWidget(self.activity_table)
        body.addWidget(activity, 2)

        side = QVBoxLayout()
        side.setSpacing(14)
        quick = Card("دسترسی سریع")
        for text, key in (
            ("ورود به حساب شخصی", "account"),
            ("اتصال بات رسمی", "connection"),
            ("مدیریت مخاطبان", "contacts"),
            ("شروع کمپین", "campaign"),
            ("مشاهده گزارش‌ها", "logs"),
        ):
            button = make_button(text)
            button.clicked.connect(lambda _=False, k=key: self._navigate(k))
            quick.body.addWidget(button)
        side.addWidget(quick)

        guide = Card("راهنمای سریع")
        steps = QLabel(
            "۱. در صفحه «حساب شخصی» با شماره و کد وارد شوید، یا در «اتصال بات» توکن بات را بدهید.\n"
            "۲. شماره مخاطبان را با فایل CSV یا Excel وارد کنید.\n"
            "۳. رضایت مخاطب را ثبت کنید.\n"
            "۴. متن کمپین را بنویسید و با فاصله زمانی ایمن اجرا کنید."
        )
        steps.setObjectName("muted")
        steps.setWordWrap(True)
        guide.body.addWidget(steps)
        side.addWidget(guide)
        side.addStretch(1)
        body.addLayout(side, 1)

        layout.addLayout(body, 1)

    # ------------------------------------------------------------------ view
    def refresh(self) -> None:
        self._refresh_stats()
        self._refresh_activity()

    def _refresh_stats(self) -> None:
        ctx = self.ctx
        if ctx.connection.is_connected:
            bot = ctx.connection.bot
            title = bot.get("bot_title") or bot.get("username") or "بات"
            self.connection_card.set_value("متصل", title, "success")
        elif ctx.account_mode:
            title = str((ctx.account.status().get("account") or {}).get("title") or "")
            self.connection_card.set_value("متصل", f"حساب شخصی {title}".strip(), "success")
        else:
            self.connection_card.set_value("قطع", "روی «حساب شخصی» یا «اتصال بات» بزنید", "danger")

        stats = ctx.contacts.stats()
        self.contacts_card.set_value(str(stats["total"]), f"{stats['revoked']} انصراف داده", "accent")
        self.reachable_card.set_value(
            str(stats["reachable"]),
            f"{stats['granted'] - stats['reachable']} بدون شناسه چت",
            "info",
        )

        today = datetime.now(timezone.utc).date().isoformat()
        sent_today = failed_today = 0
        for entry in ctx.log.entries(limit=5000):
            if not str(entry.get("timestamp", "")).startswith(today):
                continue
            if entry.get("status") == "sent":
                sent_today += 1
            elif entry.get("status") == "failed":
                failed_today += 1
        self.sent_card.set_value(str(sent_today), "از شروع امروز", "success")
        self.failed_card.set_value(str(failed_today), "از شروع امروز", "danger" if failed_today else "neutral")

    def _refresh_activity(self) -> None:
        entries = [
            e for e in self.ctx.log.entries(limit=200)
            if e.get("status") in ("sent", "failed", "skipped")
        ]
        self.activity_table.setRowCount(0)
        for entry in entries[:8]:
            row = self.activity_table.rowCount()
            self.activity_table.insertRow(row)
            detail = entry.get("error") or entry.get("message", "")
            values = [format_clock(entry.get("timestamp")), entry.get("phone") or "—", LEVEL_TEXT.get(entry.get("level"), ""), detail]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if column == 2:
                    tone = {"SUCCESS": "success", "WARNING": "warning", "ERROR": "danger"}.get(
                        entry.get("level"), "info"
                    )
                    item.setForeground(QColor(TONE_COLORS[tone]))
                self.activity_table.setItem(row, column, item)
        if not entries:
            self.activity_table.setRowCount(1)
            item = QTableWidgetItem("هنوز ارسالی ثبت نشده است.")
            item.setTextAlignment(Qt.AlignCenter)
            self.activity_table.setItem(0, 0, item)
            self.activity_table.setSpan(0, 0, 1, self.activity_table.columnCount())
