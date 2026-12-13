"""Campaign page: recipients, delays, progress and per-send results."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.engine import CampaignConfig
from ...core.models import SendRecord
from ...core.storage import AppSettings
from ..context import AppContext
from ..dialogs import show_error, show_info
from ..formatting import STATUS_TEXT, format_clock
from ..widgets import Badge, Card, make_button, make_table, page_header, hint_label
from ..workers import CampaignWorker


class CampaignPage(QWidget):
    """Starts and stops the background send loop."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self._worker: CampaignWorker | None = None
        self._counters = {"sent": 0, "failed": 0, "skipped": 0}
        self._total = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(page_header("کمپین ارسال", "ارسال متن به مخاطبان دارای رضایت با فاصله زمانی"))

        top = QGridLayout()
        top.setSpacing(14)

        compose = Card("متن کمپین")
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("متن پیامی که برای مخاطبان مجاز ارسال می‌شود…")
        self.editor.setMinimumHeight(150)
        compose.body.addWidget(self.editor)
        self.template_label = QLabel("")
        self.template_label.setObjectName("muted")
        compose.body.addWidget(self.template_label)
        top.addWidget(compose, 0, 0)

        settings_card = Card("تنظیمات ارسال")
        delay_grid = QGridLayout()
        delay_grid.setSpacing(8)
        self.min_delay = QDoubleSpinBox()
        self.max_delay = QDoubleSpinBox()
        for box in (self.min_delay, self.max_delay):
            box.setRange(1, 3600)
            box.setDecimals(0)
            box.setSuffix(" ثانیه")
            box.setSingleStep(1)
        self.min_delay.setValue(self.ctx.settings.min_delay)
        self.max_delay.setValue(self.ctx.settings.max_delay)
        delay_grid.addWidget(QLabel("حداقل فاصله:"), 0, 0)
        delay_grid.addWidget(self.min_delay, 0, 1)
        delay_grid.addWidget(QLabel("حداکثر فاصله:"), 1, 0)
        delay_grid.addWidget(self.max_delay, 1, 1)
        settings_card.body.addLayout(delay_grid)

        self.recipients_label = QLabel("")
        self.recipients_label.setObjectName("muted")
        self.recipients_label.setWordWrap(True)
        settings_card.body.addWidget(self.recipients_label)
        settings_card.body.addWidget(
            hint_label(
                "فاصله زمانی برای رعایت محدودیت‌های رسمی سرویس و پخش بار ارسال است. "
                "ارسال به مخاطب بدون رضایت انجام نمی‌شود."
            )
        )
        settings_card.setMinimumWidth(340)
        top.addWidget(settings_card, 0, 1)
        top.setColumnStretch(0, 3)
        top.setColumnStretch(1, 2)

        layout.addLayout(top)

        controls = Card()
        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        self.start_button = make_button("شروع ارسال", "primary")
        self.start_button.clicked.connect(self._on_start)
        self.stop_button = make_button("توقف", "danger")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self._on_stop)
        button_row.addWidget(self.start_button)
        button_row.addWidget(self.stop_button)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        button_row.addWidget(self.progress, 1)

        self.badge = Badge("آماده", "neutral")
        button_row.addWidget(self.badge)
        controls.body.addLayout(button_row)

        counters = QHBoxLayout()
        counters.setSpacing(18)
        self.sent_label = QLabel("ارسال‌شده: 0")
        self.failed_label = QLabel("ناموفق: 0")
        self.skipped_label = QLabel("رد‌شده: 0")
        self.remaining_label = QLabel("باقی‌مانده: 0")
        for label in (self.sent_label, self.failed_label, self.skipped_label, self.remaining_label):
            counters.addWidget(label)
        counters.addStretch(1)
        controls.body.addLayout(counters)
        layout.addWidget(controls)

        results = Card("نتیجه هر ارسال")
        self.table = make_table(["زمان", "شماره", "نام", "وضعیت", "جزئیات"], stretch_column=4)
        results.body.addWidget(self.table)
        layout.addWidget(results, 1)

    # ------------------------------------------------------------------ state
    def _set_running(self, running: bool) -> None:
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        self.editor.setEnabled(not running)
        self.min_delay.setEnabled(not running)
        self.max_delay.setEnabled(not running)
        if running:
            self.badge.setText("در حال ارسال")
            self.badge.set_tone("accent")
        elif self.badge.text() == "در حال ارسال":
            self.badge.setText("متوقف")
            self.badge.set_tone("warning")

    def set_message(self, text: str) -> None:
        self.editor.setPlainText(text)

    def is_running(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    # ---------------------------------------------------------------- actions
    def _on_start(self) -> None:
        if self.is_running():
            return
        transport = self.ctx.active_transport()
        if transport is None:
            show_error(
                self,
                "کانالی متصل نیست",
                "ابتدا در صفحه «حساب شخصی» وارد شوید یا در صفحه «اتصال بات» بات را وصل کنید.",
            )
            return

        if self.ctx.account_mode and self.min_delay.value() < 60:
            # A person cannot write to strangers faster than this; keep it slow.
            self.min_delay.setValue(60)
            if self.max_delay.value() < 300:
                self.max_delay.setValue(300)
            show_info(
                self,
                "فاصله زمانی تنظیم شد",
                "برای حساب شخصی، حداقل فاصله ۶۰ ثانیه و حداکثر ۳۰۰ ثانیه شد تا ارسال شبیه رفتار یک انسان باشد.",
            )

        text = self.editor.toPlainText().strip()
        config = CampaignConfig(text, self.min_delay.value(), self.max_delay.value())
        problem = config.validate()
        if problem:
            show_error(self, "تنظیمات نامعتبر", problem)
            return

        recipients = self.ctx.recipients()
        if not recipients:
            show_info(
                self,
                "مخاطب مجاز نیست",
                "هیچ مخاطبی رضایت نداده است.\n"
                "در صفحه «مخاطبان» رضایت را ثبت کنید؛ برای کانال بات، شناسه چت هم لازم است.",
            )
            return

        self.ctx.save_settings(AppSettings(config.min_delay, config.max_delay))
        self.table.setRowCount(0)
        self.progress.setRange(0, len(recipients))
        self.progress.setValue(0)
        self._update_counters({"sent": 0, "failed": 0, "skipped": 0}, len(recipients))

        self._worker = CampaignWorker(self.ctx, config)
        self._worker.progress.connect(self._on_progress)
        self._worker.result.connect(self._on_result)
        self._worker.finished_run.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._counters = {"sent": 0, "failed": 0, "skipped": 0}
        self._total = len(recipients)
        self._worker.start()
        self._set_running(True)
        self.ctx.log.log(
            "INFO",
            "کمپین آغاز شد",
            total=len(recipients),
            min_delay=config.min_delay,
            max_delay=config.max_delay,
        )

    def _on_stop(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self.stop_button.setEnabled(False)
            self.badge.setText("در حال توقف…")
            self.badge.set_tone("warning")

    def _on_progress(self, done: int, total: int) -> None:
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(done)
        self.remaining_label.setText(f"باقی‌مانده: {max(total - done, 0)}")

    def _on_result(self, record: SendRecord) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        values = [
            format_clock(record.sent_at),
            record.phone,
            record.contact_name or "—",
            STATUS_TEXT.get(record.status.value, record.status.value),
            record.error or (f"شناسه پیام: {record.message_id}" if record.message_id else "—"),
        ]
        for column, value in enumerate(values):
            item = QTableWidgetItem(str(value))
            item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, column, item)
        self.table.scrollToBottom()

        counters = self._counters or {"sent": 0, "failed": 0, "skipped": 0}
        counters[record.status.value] = counters.get(record.status.value, 0) + 1
        self._counters = counters
        self._update_counters(counters, getattr(self, "_total", 0))

    def _update_counters(self, counters: dict, total: int) -> None:
        done = sum(counters.values())
        self.sent_label.setText(f"ارسال‌شده: {counters.get('sent', 0)}")
        self.failed_label.setText(f"ناموفق: {counters.get('failed', 0)}")
        self.skipped_label.setText(f"رد‌شده: {counters.get('skipped', 0)}")
        self.remaining_label.setText(f"باقی‌مانده: {max(total - done, 0)}")

    def _on_finished(self, run) -> None:
        self._set_running(False)
        stats = run.stats
        if stats.aborted:
            self.badge.setText("متوقف شد")
            self.badge.set_tone("warning")
        elif stats.failed:
            self.badge.setText("پایان با خطا")
            self.badge.set_tone("warning")
        else:
            self.badge.setText("پایان یافت")
            self.badge.set_tone("success")
        self.ctx.log.log(
            "INFO",
            "کمپین پایان یافت",
            sent=stats.sent,
            failed=stats.failed,
            skipped=stats.skipped,
            aborted=stats.aborted,
        )
        self._worker = None
        self.ctx.contacts_changed.emit()
        self.ctx.campaign_finished.emit(run)

    def _on_failed(self, message: str) -> None:
        self._set_running(False)
        self.badge.setText("خطا")
        self.badge.set_tone("danger")
        self._worker = None
        show_error(self, "کمپین اجرا نشد", message)

    # ------------------------------------------------------------------- view
    def refresh(self) -> None:
        stats = self.ctx.contacts.stats()
        channel = "حساب شخصی" if self.ctx.account_mode else ("بات رسمی" if self.ctx.connection.is_connected else "بدون کانال")
        self.recipients_label.setText(
            f"کانال ارسال: {channel} · مخاطبان مجاز: {len(self.ctx.recipients())} از {stats['total']}"
        )
        if not self.is_running():
            self.start_button.setEnabled(self.ctx.active_transport() is not None)

    def shutdown(self) -> None:
        """Stop the campaign cleanly when the window closes."""
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self._worker.wait(5000)
