"""Contacts page: import, edit, consent and removal."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.contacts import ContactRepository
from ...core.importers import parse_contact_file
from ...core.models import Consent, Contact
from ...core.phone import normalize_phone
from ..context import AppContext
from ..dialogs import confirm, show_error, show_info
from ..formatting import format_time
from ..widgets import make_button, make_table, page_header

CONSENT_OPTIONS = [
    (Consent.GRANTED, "رضایت داده"),
    (Consent.UNKNOWN, "نامشخص"),
    (Consent.REVOKED, "لغو عضویت"),
]


class ContactDialog(QDialog):
    """Add or edit one contact."""

    def __init__(self, parent: QWidget | None = None, contact: Contact | None = None):
        super().__init__(parent)
        self.setWindowTitle("ویرایش مخاطب" if contact else "افزودن مخاطب")
        self.setMinimumWidth(420)
        self._contact = contact

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight)

        self.name_input = QLineEdit(contact.name if contact else "")
        self.name_input.setPlaceholderText("اختیاری")
        self.phone_input = QLineEdit(contact.phone if contact else "")
        self.phone_input.setPlaceholderText("09121234567")
        self.chat_input = QLineEdit(contact.chat_id if contact else "")
        self.chat_input.setPlaceholderText("مثال: c0A1b2…")

        self.consent_input = QComboBox()
        for consent, label in CONSENT_OPTIONS:
            self.consent_input.addItem(label, consent)
        if contact:
            index = [c for c, _ in CONSENT_OPTIONS].index(contact.consent)
            self.consent_input.setCurrentIndex(index)

        self.note_input = QPlainTextEdit(contact.note if contact else "")
        self.note_input.setFixedHeight(64)

        form.addRow("نام:", self.name_input)
        form.addRow("شماره موبایل:", self.phone_input)
        form.addRow("شناسه چت:", self.chat_input)
        form.addRow("وضعیت رضایت:", self.consent_input)
        form.addRow("یادداشت:", self.note_input)
        layout.addLayout(form)

        tip = QLabel("شناسه چت از روبیکا می‌آید؛ فقط مخاطبانی که بات را استارت کرده‌اند شناسه دارند.")
        tip.setObjectName("muted")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = make_button("انصراف")
        cancel.clicked.connect(self.reject)
        save = make_button("ذخیره", "primary")
        save.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def values(self) -> dict:
        return {
            "name": self.name_input.text(),
            "phone": self.phone_input.text(),
            "chat_id": self.chat_input.text(),
            "consent": self.consent_input.currentData(),
            "note": self.note_input.toPlainText(),
        }


class ContactsPage(QWidget):
    """Table of contacts with import and consent actions."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self._contacts: list[Contact] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(page_header("مخاطبان", "ورود از CSV/Excel، اعتبارسنجی شماره‌ها و ثبت رضایت"))

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        add_button = make_button("افزودن مخاطب", "primary")
        add_button.clicked.connect(self._on_add)
        import_button = make_button("ورود از فایل")
        import_button.clicked.connect(self._on_import)
        edit_button = make_button("ویرایش")
        edit_button.clicked.connect(self._on_edit)
        delete_button = make_button("حذف", "danger")
        delete_button.clicked.connect(self._on_delete)
        toolbar.addWidget(add_button)
        toolbar.addWidget(import_button)
        toolbar.addWidget(edit_button)
        toolbar.addWidget(delete_button)
        toolbar.addStretch(1)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("جست‌وجوی نام یا شماره…")
        self.search_input.setMaximumWidth(240)
        self.search_input.textChanged.connect(self._apply_filter)
        toolbar.addWidget(self.search_input)
        layout.addLayout(toolbar)

        consent_bar = QHBoxLayout()
        consent_bar.setSpacing(8)
        grant = make_button("ثبت رضایت")
        grant.clicked.connect(lambda: self._set_consent(Consent.GRANTED))
        revoke = make_button("لغو عضویت")
        revoke.clicked.connect(lambda: self._set_consent(Consent.REVOKED))
        consent_bar.addWidget(grant)
        consent_bar.addWidget(revoke)
        consent_bar.addStretch(1)
        self.summary_label = QLabel("")
        self.summary_label.setObjectName("muted")
        consent_bar.addWidget(self.summary_label)
        layout.addLayout(consent_bar)

        self.table = make_table(
            ["نام", "شماره موبایل", "شناسه چت", "وضعیت رضایت", "آخرین ارسال"], stretch_column=0
        )
        self.table.doubleClicked.connect(lambda _index: self._on_edit())
        layout.addWidget(self.table, 1)

        self.empty_label = QLabel("فهرست مخاطبان خالی است. یک فایل CSV یا Excel وارد کنید.")
        self.empty_label.setObjectName("muted")
        self.empty_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.empty_label)

    # ---------------------------------------------------------------- helpers
    def _selected_ids(self) -> list[str]:
        rows = {index.row() for index in self.table.selectedItems()}
        ids = []
        for row in rows:
            item = self.table.item(row, 0)
            if item and item.data(Qt.UserRole):
                ids.append(item.data(Qt.UserRole))
        return ids

    def _apply_filter(self) -> None:
        query = self.search_input.text().strip().lower()
        if not query:
            visible = self._contacts
        else:
            visible = [
                c for c in self._contacts
                if query in c.name.lower() or query in c.phone or query in c.chat_id.lower()
            ]
        self._fill_table(visible)

    def _fill_table(self, contacts: list[Contact]) -> None:
        self.table.setRowCount(0)
        for contact in contacts:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [
                contact.name or "—",
                contact.phone,
                contact.chat_id or "—",
                contact.consent.label,
                format_time(contact.last_sent_at),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if column == 0:
                    item.setData(Qt.UserRole, contact.id)
                if column == 3:
                    color = {
                        Consent.GRANTED: "#2bd39a",
                        Consent.REVOKED: "#f2697d",
                        Consent.UNKNOWN: "#f4b45a",
                    }[contact.consent]
                    from PySide6.QtGui import QColor

                    item.setForeground(QColor(color))
                self.table.setItem(row, column, item)
        self.empty_label.setVisible(not contacts)

    # ------------------------------------------------------------------ data
    def refresh(self) -> None:
        self._contacts = self.ctx.contacts.all()
        self._apply_filter()
        stats = self.ctx.contacts.stats()
        self.summary_label.setText(
            f"{stats['total']} مخاطب · {stats['granted']} رضایت‌داده · {stats['reachable']} آماده ارسال"
        )

    # --------------------------------------------------------------- actions
    def _repository(self) -> ContactRepository:
        return self.ctx.contacts

    def _on_add(self) -> None:
        dialog = ContactDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        values = dialog.values()
        try:
            self._repository().add(
                values["phone"],
                name=values["name"],
                chat_id=values["chat_id"],
                consent=values["consent"],
            )
        except ValueError as exc:
            show_error(self, "شماره نامعتبر", str(exc))
            return
        self.ctx.log.log("INFO", "مخاطب جدید افزوده شد", phone=normalize_phone(values["phone"]) or "")
        self._changed()

    def _on_edit(self) -> None:
        ids = self._selected_ids()
        if not ids:
            show_info(self, "انتخاب مخاطب", "ابتدا یک مخاطب را از فهرست انتخاب کنید.")
            return
        contact = self._repository().get(ids[0])
        if contact is None:
            return
        dialog = ContactDialog(self, contact)
        if dialog.exec() != QDialog.Accepted:
            return
        values = dialog.values()
        try:
            self._repository().update(
                contact.id,
                phone=values["phone"],
                name=values["name"],
                chat_id=values["chat_id"],
                consent=values["consent"],
                note=values["note"],
            )
        except ValueError as exc:
            show_error(self, "ذخیره نشد", str(exc))
            return
        self._changed()

    def _on_delete(self) -> None:
        ids = self._selected_ids()
        if not ids:
            show_info(self, "حذف مخاطب", "ابتدا یک مخاطب را انتخاب کنید.")
            return
        if not confirm(self, "حذف مخاطب", f"{len(ids)} مخاطب حذف شود؟", ok_text="حذف کن"):
            return
        removed = self._repository().delete_many(ids)
        self.ctx.log.log("INFO", f"{removed} مخاطب حذف شد")
        self._changed()

    def _set_consent(self, consent: Consent) -> None:
        ids = self._selected_ids()
        if not ids:
            show_info(self, "وضعیت رضایت", "ابتدا یک مخاطب را انتخاب کنید.")
            return
        for contact_id in ids:
            self._repository().set_consent(contact_id, consent)
        self.ctx.log.log("INFO", f"وضعیت رضایت {len(ids)} مخاطب تغییر کرد", status=consent.value)
        self._changed()

    def _on_import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب فایل مخاطبان", "", "فایل مخاطبین (*.csv *.xlsx *.xlsm)"
        )
        if not path:
            return
        try:
            parsed = parse_contact_file(path)
        except (ValueError, OSError) as exc:
            show_error(self, "خواندن فایل ناموفق بود", str(exc))
            return

        summary = self._repository().add_many(parsed.rows)
        details = ""
        if summary.invalid_details:
            sample = "\n".join(f"• {raw}: {why}" for raw, why in summary.invalid_details[:5])
            details = f"\n\nنمونه شماره‌های نامعتبر:\n{sample}"
        self.ctx.log.log(
            "INFO",
            "ورود مخاطبان از فایل",
            added=summary.added,
            duplicates=summary.duplicates,
            invalid=summary.invalid,
        )
        show_info(
            self,
            "نتیجه ورود مخاطبان",
            f"{summary.message}\n\n{summary.total} ردیف خوانده شد.{details}",
        )
        self._changed()

    def _changed(self) -> None:
        self.refresh()
        self.ctx.contacts_changed.emit()
