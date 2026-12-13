"""Messaging page: write text, keep templates, hand text to a campaign."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..context import AppContext
from ..dialogs import confirm, show_error, show_info
from ..widgets import Card, make_button, page_header

MAX_LENGTH = 4096


class MessagingPage(QWidget):
    """A simple message composer plus saved texts."""

    def __init__(
        self,
        ctx: AppContext,
        use_in_campaign: Callable[[str], None],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.ctx = ctx
        self._use_in_campaign = use_in_campaign

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(page_header("پیام‌ها", "متن پیام را بنویسید و برای کمپین ذخیره کنید"))

        body = QHBoxLayout()
        body.setSpacing(14)

        composer = Card("متن پیام")
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("متن پیام خود را اینجا بنویسید…")
        self.editor.setMinimumHeight(220)
        self.editor.textChanged.connect(self._update_counter)
        composer.body.addWidget(self.editor)

        counter_row = QHBoxLayout()
        self.counter = QLabel(f"0 / {MAX_LENGTH}")
        self.counter.setObjectName("muted")
        counter_row.addWidget(self.counter)
        counter_row.addStretch(1)
        clear_button = make_button("پاک کردن")
        clear_button.clicked.connect(self.editor.clear)
        save_button = make_button("ذخیره متن")
        save_button.clicked.connect(self._on_save)
        send_button = make_button("استفاده در کمپین", "primary")
        send_button.clicked.connect(self._on_use)
        counter_row.addWidget(clear_button)
        counter_row.addWidget(save_button)
        counter_row.addWidget(send_button)
        composer.body.addLayout(counter_row)
        body.addWidget(composer, 2)

        templates = Card("متن‌های ذخیره‌شده")
        self.template_list = QListWidget()
        self.template_list.itemDoubleClicked.connect(lambda _item: self._on_load())
        templates.body.addWidget(self.template_list, 1)
        template_buttons = QHBoxLayout()
        load_button = make_button("بارگذاری")
        load_button.clicked.connect(self._on_load)
        delete_button = make_button("حذف", "danger")
        delete_button.clicked.connect(self._on_delete)
        template_buttons.addWidget(load_button)
        template_buttons.addWidget(delete_button)
        templates.body.addLayout(template_buttons)
        body.addWidget(templates, 1)

        layout.addLayout(body)

        tip = QLabel(
            "متن یکسان برای همه مخاطبان مجاز ارسال می‌شود. "
            "روش رسمی روبیکا فقط با شناسه چت کار می‌کند، بنابراین پیش از ارسال، "
            "رضایت مخاطب و شناسه چت او را بررسی کنید."
        )
        tip.setObjectName("muted")
        tip.setWordWrap(True)
        layout.addWidget(tip)

    # ------------------------------------------------------------------ logic
    def _update_counter(self) -> None:
        length = len(self.editor.toPlainText())
        self.counter.setText(f"{length} / {MAX_LENGTH}")
        if length > MAX_LENGTH:
            self.counter.setStyleSheet("color: #f2697d;")
        else:
            self.counter.setStyleSheet("")

    def set_message(self, text: str) -> None:
        self.editor.setPlainText(text)

    def _on_save(self) -> None:
        text = self.editor.toPlainText().strip()
        if not text:
            show_error(self, "متن خالی", "ابتدا متن پیام را بنویسید.")
            return
        if len(text) > MAX_LENGTH:
            show_error(self, "متن طولانی", f"حداکثر طول پیام {MAX_LENGTH} نویسه است.")
            return
        title = text.splitlines()[0][:40]
        self.ctx.templates.add(title, text)
        self.refresh()
        self.ctx.log.log("INFO", "متن پیام ذخیره شد")

    def _current_template(self) -> dict | None:
        item = self.template_list.currentItem()
        if item is None:
            return None
        templates = self.ctx.templates.all()
        index = item.data(Qt.UserRole)
        if isinstance(index, int) and 0 <= index < len(templates):
            return templates[index]
        return None

    def _on_load(self) -> None:
        template = self._current_template()
        if template is None:
            show_info(self, "بارگذاری متن", "ابتدا یک متن ذخیره‌شده را انتخاب کنید.")
            return
        self.editor.setPlainText(template["body"])

    def _on_delete(self) -> None:
        template = self._current_template()
        if template is None:
            return
        if not confirm(self, "حذف متن", "این متن ذخیره‌شده حذف شود؟", ok_text="حذف کن"):
            return
        self.ctx.templates.delete(self.template_list.currentItem().data(Qt.UserRole))
        self.refresh()

    def _on_use(self) -> None:
        text = self.editor.toPlainText().strip()
        if not text:
            show_error(self, "متن خالی", "ابتدا متن پیام را بنویسید.")
            return
        self._use_in_campaign(text)

    def refresh(self) -> None:
        self.template_list.clear()
        for index, template in enumerate(self.ctx.templates.all()):
            item = QListWidgetItem(template.get("title") or template["body"][:40])
            item.setData(Qt.UserRole, index)
            item.setToolTip(template["body"][:300])
            self.template_list.addItem(item)
        self._update_counter()
