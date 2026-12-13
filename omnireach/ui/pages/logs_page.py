"""Logs page: every operation with time, status and error reason."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..context import AppContext
from ..dialogs import confirm, show_error, show_info
from ..formatting import LEVEL_TEXT, STATUS_TEXT, format_time
from ..widgets import make_button, make_table, page_header


class LogsPage(QWidget):
    """Read-only table over :class:`omnireach.core.logs.LogService`."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(page_header("گزارش‌ها", "زمان، وضعیت و علت خطای هر عملیات"))

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.level_filter = QComboBox()
        for label, value in (
            ("همه سطوح", None),
            ("موفق", "SUCCESS"),
            ("اطلاع", "INFO"),
            ("هشدار", "WARNING"),
            ("خطا", "ERROR"),
        ):
            self.level_filter.addItem(label, value)
        self.level_filter.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self.level_filter)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("جست‌وجو در پیام‌ها یا شماره‌ها…")
        self.search_input.setMaximumWidth(260)
        self.search_input.textChanged.connect(self.refresh)
        toolbar.addWidget(self.search_input)
        toolbar.addStretch(1)

        refresh_button = make_button("تازه‌سازی")
        refresh_button.clicked.connect(self.refresh)
        export_button = make_button("خروجی CSV")
        export_button.clicked.connect(self._on_export)
        clear_button = make_button("پاک کردن گزارش", "danger")
        clear_button.clicked.connect(self._on_clear)
        toolbar.addWidget(refresh_button)
        toolbar.addWidget(export_button)
        toolbar.addWidget(clear_button)
        layout.addLayout(toolbar)

        self.table = make_table(["زمان", "سطح", "پیام", "شماره", "وضعیت", "خطا"], stretch_column=2)
        layout.addWidget(self.table, 1)

        self.count_label = QLabel("")
        self.count_label.setObjectName("muted")
        layout.addWidget(self.count_label)

        # Refreshing on a timer keeps GUI updates on the main thread.
        self._timer = QTimer(self)
        self._timer.setInterval(3000)
        self._timer.timeout.connect(self.refresh)

    # ------------------------------------------------------------------ data
    def refresh(self) -> None:
        level = self.level_filter.currentData()
        query = self.search_input.text().strip().lower()
        entries = self.ctx.log.entries(limit=1000, level=level)
        if query:
            entries = [
                e for e in entries
                if query in str(e.get("message", "")).lower()
                or query in str(e.get("phone", "")).lower()
                or query in str(e.get("error", "")).lower()
            ]

        self.table.setRowCount(0)
        for entry in entries:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [
                format_time(entry.get("timestamp")),
                LEVEL_TEXT.get(entry.get("level", ""), entry.get("level", "")),
                entry.get("message", ""),
                entry.get("phone") or "—",
                STATUS_TEXT.get(entry.get("status"), entry.get("status") or "—"),
                entry.get("error") or "—",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row, column, item)

        self.count_label.setText(f"{len(entries)} ردیف نمایش داده شد.")

    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        self.refresh()
        self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self._timer.stop()
        super().hideEvent(event)

    # --------------------------------------------------------------- actions
    def _on_export(self) -> None:
        default = str(Path(self.ctx.data_dir) / "omnireach-logs.csv")
        path, _ = QFileDialog.getSaveFileName(self, "ذخیره گزارش", default, "فایل CSV (*.csv)")
        if not path:
            return
        try:
            count = self.ctx.log.export_csv(Path(path))
        except OSError as exc:
            show_error(self, "خروجی گرفته نشد", str(exc))
            return
        show_info(self, "خروجی CSV", f"{count} ردیف در فایل ذخیره شد:\n{path}")

    def _on_clear(self) -> None:
        if not confirm(self, "پاک کردن گزارش", "همه گزارش‌ها پاک شوند؟ این کار برگشت‌پذیر نیست.", ok_text="پاک کن"):
            return
        self.ctx.log.clear()
        self.refresh()
