"""Automation tools: number list, categories and slow delivery."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QStringListModel, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QProgressBar,
    QSpinBox,
    QTabWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.automation import KINDS, Category, PhoneEntry
from ...core.excel import TEMPLATE_FILENAME, make_template, read_contacts
from ...core.workflow import ACTION_LABELS, CLICK_ACTIONS, WorkflowStep
from ..broadcast import MIN_DELAY, BroadcastRunner
from ..context import AppContext
from ..rubika_browser import RubikaBrowser
from ..theme import COLORS
from ..widgets import Card, hint_label, make_button, make_table, notice_label

REGISTER_GAP_MS = 2000  # pause between two contacts


def _status_label(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setObjectName("muted")
    return label


def _set_status(label: QLabel, text: str, tone: str = "muted") -> None:
    label.setText(text)
    color = COLORS.get(tone, COLORS["muted"])
    label.setStyleSheet(f"color: {color};")


class PhoneListTab(QWidget):
    """Name + number rows, registered in the Rubika contacts one by one."""

    view_browser = Signal()  # ask the page to show the Rubika browser
    open_workflow = Signal()  # ask the page to show the workflow tab
    contacts_imported = Signal()  # Excel rows went to the list and categories

    def __init__(self, ctx: AppContext, browser: RubikaBrowser, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.browser = browser
        self._queue: list[PhoneEntry] = []
        self._active: PhoneEntry | None = None
        self._registering = False
        self._failed = 0
        self._delay_ms = REGISTER_GAP_MS

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        layout.addWidget(
            hint_label(
                "شماره‌ها را با نام وارد کنید و در لیست پایین جمع کنید. وقتی «ثبت در روبیکا» را "
                "بزنید، برنامه خودش سراغ صفحه روبیکا می‌رود، مداد را می‌زند، از منو «پیام جدید» را "
                "انتخاب می‌کند، + را می‌زند، فرم "
                "«افزودن مخاطب جدید» را پر می‌کند و «افزودن» را می‌زند. بین کلیک‌ها به اندازه "
                "«تاخیر بین کلیک‌ها» صبر می‌کند (پیش‌فرض ۲ ثانیه) و این کار را برای همه شماره‌های ثبت‌نشده تکرار می‌کند."
            )
        )

        form = Card("افزودن به لیست")
        row = QHBoxLayout()
        row.setSpacing(8)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("نام مخاطب")
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("شماره موبایل، نمونه: 09121234567")
        add_button = make_button("افزودن", "primary")
        add_button.clicked.connect(self._add)
        row.addWidget(self.name_input, 1)
        row.addWidget(self.phone_input, 1)
        row.addWidget(add_button)
        form.body.addLayout(row)
        layout.addWidget(form)

        excel = Card("ورود از فایل اکسل")
        excel_row = QHBoxLayout()
        excel_row.setSpacing(8)
        self.excel_button = make_button(
            "بارگذاری فایل اکسل",
            "primary",
            "فایل اکسل با ستون‌های «نام»، «نام خانوادگی»، «دسته‌بندی» و «شماره تلفن یا آیدی» را "
            "انتخاب کنید تا شماره‌ها به لیست و هم شماره‌ها هم آیدی‌ها به دسته‌بندی اضافه شوند.",
        )
        self.excel_button.clicked.connect(self._import_excel)
        self.template_button = make_button(
            "دریافت فایل نمونه اکسل",
            tooltip="فایل اکسل خالی با سرستون‌های آماده را ذخیره کنید",
        )
        self.template_button.clicked.connect(self._save_template)
        excel_row.addWidget(self.excel_button)
        excel_row.addWidget(self.template_button)
        excel_row.addStretch(1)
        excel.body.addLayout(excel_row)
        excel.body.addWidget(
            hint_label(
                "ستون‌های فایل: «نام»، «نام خانوادگی»، «دسته‌بندی»، «شماره تلفن یا آیدی». "
                "شماره‌ها به لیست شماره‌ها اضافه می‌شوند. شماره‌ها و آیدی‌ها در دسته‌بندیِ "
                "نوشته‌شده قرار می‌گیرند و دسته جدید خودکار ساخته می‌شود. برای آیدی، ستون "
                "دسته‌بندی را پر کنید. موردهای تکراری دوباره اضافه نمی‌شوند."
            )
        )
        layout.addWidget(excel)

        self.table = make_table(["نام", "شماره", "وضعیت در روبیکا"], stretch_column=0)
        self.table.itemSelectionChanged.connect(self._on_selection)
        layout.addWidget(self.table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.register_button = make_button("ثبت در روبیکا", "primary", "ثبت همه شماره‌های ثبت‌نشده در مخاطبین روبیکا")
        self.register_button.clicked.connect(self._register_all)
        self.register_selected_button = make_button("ثبت مورد انتخاب‌شده")
        self.register_selected_button.clicked.connect(self._register_selected)
        self.stop_button = make_button("توقف ثبت", "danger")
        self.stop_button.clicked.connect(self._stop_register)
        self.delete_button = make_button("حذف از لیست")
        self.delete_button.clicked.connect(self._delete_selected)
        self.workflow_button = make_button(
            "اصلاح مراحل (ورک‌فلو)",
            tooltip="رفتن به تب ورک‌فلو برای اصلاح مرحله‌ای که درست کار نمی‌کند، با انتخاب المان از صفحه",
        )
        self.workflow_button.clicked.connect(lambda: self.open_workflow.emit())
        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(1, 60)
        self.delay_spin.setValue(2)
        self.delay_spin.setSuffix(" ثانیه")
        self.delay_spin.setFixedWidth(130)
        self.delay_spin.setToolTip("فاصله زمانی بین کلیک‌های خودکار در روبیکا")
        self.count_label = _status_label()
        actions.addWidget(self.register_button)
        actions.addWidget(self.register_selected_button)
        actions.addWidget(self.stop_button)
        actions.addWidget(self.delete_button)
        actions.addWidget(self.workflow_button)
        actions.addSpacing(8)
        actions.addWidget(QLabel("تاخیر بین کلیک‌ها:"))
        actions.addWidget(self.delay_spin)
        actions.addStretch(1)
        actions.addWidget(self.count_label)
        layout.addLayout(actions)

        self.status = _status_label()
        layout.addWidget(self.status)

        self._sync_buttons()
        self.refresh()

    # ------------------------------------------------------------------ table
    def refresh(self) -> None:
        entries = self.ctx.store.phones()
        self.table.blockSignals(True)
        self.table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            values = [entry.name or "—", entry.phone, "ثبت شده" if entry.registered else "ثبت نشده"]
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if column == 0:
                    item.setData(Qt.UserRole, entry.id)
                self.table.setItem(row, column, item)
        self.table.blockSignals(False)
        pending = sum(1 for entry in entries if not entry.registered)
        self.count_label.setText(
            f"{len(entries)} شماره · {pending} مورد ثبت‌نشده"
        )
        self._sync_buttons()

    def _selected_id(self) -> str | None:
        items = self.table.selectedItems()
        if not items:
            return None
        first = self.table.item(items[0].row(), 0)
        return first.data(Qt.UserRole) if first is not None else None

    def _on_selection(self) -> None:
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        has_selection = self._selected_id() is not None
        busy = self._registering
        self.delete_button.setEnabled(has_selection and not busy)
        self.register_selected_button.setEnabled(has_selection and not busy)
        self.register_button.setEnabled(not busy and bool(self.ctx.store.pending_phones()))
        self.stop_button.setEnabled(busy)
        for widget in (
            self.name_input,
            self.phone_input,
            self.delay_spin,
            self.excel_button,
            self.template_button,
        ):
            widget.setEnabled(not busy)

    # ------------------------------------------------------------------ edits
    def _add(self) -> None:
        try:
            entry = self.ctx.store.add_phone(self.name_input.text(), self.phone_input.text())
        except ValueError as exc:
            _set_status(self.status, str(exc), "danger")
            return
        self.ctx.log.log("INFO", "شماره به لیست اضافه شد", phone=entry.phone)
        self.name_input.clear()
        self.phone_input.clear()
        _set_status(self.status, f"{entry.name or entry.phone} به لیست اضافه شد.", "success")
        self.refresh()

    def _delete_selected(self) -> None:
        entry_id = self._selected_id()
        if entry_id and self.ctx.store.delete_phone(entry_id):
            _set_status(self.status, "شماره از لیست حذف شد.", "muted")
            self.refresh()

    # ------------------------------------------------------------------ excel
    def _save_template(self) -> None:
        default = Path.home() / TEMPLATE_FILENAME
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره فایل نمونه اکسل", str(default), "فایل اکسل (*.xlsx)"
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            target = make_template(path)
        except (ValueError, OSError) as exc:
            _set_status(self.status, f"فایل نمونه ذخیره نشد: {exc}", "danger")
            return
        _set_status(self.status, f"فایل نمونه ذخیره شد: {target}", "success")
        self.ctx.log.log("INFO", "فایل نمونه اکسل ذخیره شد", path=str(target))

    def _import_excel(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "بارگذاری فایل اکسل", str(Path.home()), "فایل اکسل (*.xlsx *.xlsm)"
        )
        if not path:
            return
        try:
            rows = read_contacts(path)
        except ValueError as exc:
            _set_status(self.status, str(exc), "danger")
            return
        if not rows:
            _set_status(
                self.status,
                "در فایل اکسل ردیف داده‌ای پیدا نشد. سرستون‌ها را نگه دارید و ردیف‌ها را از زیر آن پر کنید.",
                "danger",
            )
            return
        result = self.ctx.store.import_contacts(
            [
                {
                    "name": row.full_name,
                    "category": row.category,
                    "contact": row.contact,
                    "row": row.row,
                }
                for row in rows
            ]
        )
        self.refresh()
        self.contacts_imported.emit()
        self.ctx.log.log(
            "INFO",
            "فایل اکسل بارگذاری شد",
            phones=result["phones_added"],
            members=result["members_added"],
            categories=result["categories_created"],
            skipped=len(result["skipped"]),
        )
        parts = [f"{result['phones_added']} شماره به لیست اضافه شد"]
        if result["phones_existing"]:
            parts.append(f"{result['phones_existing']} شماره قبلاً در لیست بود")
        parts.append(f"{result['members_added']} عضو به دسته‌ها اضافه شد")
        if result["members_existing"]:
            parts.append(f"{result['members_existing']} عضو قبلاً در دسته بود")
        if result["categories_created"]:
            parts.append(f"{result['categories_created']} دسته ساخته شد")
        text = "، ".join(parts) + "."
        skipped = result["skipped"]
        if skipped:
            first = skipped[0]
            text += (
                f" {len(skipped)} ردیف رد شد (مثلاً ردیف {first['row']}: {first['reason']})"
            )
            _set_status(self.status, text, "warning")
        else:
            _set_status(self.status, text, "success")

    # ------------------------------------------------------------- registering
    def _register_selected(self) -> None:
        entry_id = self._selected_id()
        if not entry_id:
            return
        entry = next((item for item in self.ctx.store.phones() if item.id == entry_id), None)
        if entry is not None:
            self._start_register([entry])

    def _register_all(self) -> None:
        pending = self.ctx.store.pending_phones()
        if not pending:
            _set_status(self.status, "همه شماره‌ها قبلاً ثبت شده‌اند.", "muted")
            return
        self._start_register(pending)

    def _start_register(self, entries: list[PhoneEntry]) -> None:
        if not self.browser.available:
            _set_status(self.status, "مرورگر داخلی روبیکا در دسترس نیست.", "danger")
            return
        self._queue = list(entries)
        self._failed = 0
        self._delay_ms = self.delay_spin.value() * 1000
        self._registering = True
        self._sync_buttons()
        self.view_browser.emit()
        self._next_register()

    def _next_register(self) -> None:
        if not self._registering or not self._queue:
            self._finish_register()
            return
        self._active = self._queue.pop(0)
        _set_status(
            self.status,
            f"در حال ثبت {self._active.name or self._active.phone} در مخاطبین روبیکا…",
            "info",
        )
        self.browser.add_contact(
            self._active.name or self._active.phone,
            self._active.phone,
            self._on_registered,
            step_ms=self._delay_ms,
            steps=self.ctx.workflow.as_dicts(),
        )

    def _on_registered(self, ok: bool, detail: str) -> None:
        entry = self._active
        if entry is None:
            return
        if ok:
            self.ctx.store.mark_registered(entry.id)
            self.ctx.log.log("SUCCESS", "مخاطب در روبیکا ثبت شد", phone=entry.phone)
        else:
            self._failed += 1
            self.ctx.log.log("ERROR", "ثبت مخاطب در روبیکا نشد", phone=entry.phone, error=detail)
        _set_status(self.status, detail, "success" if ok else "danger")
        self._active = None
        self.refresh()
        if self._registering and self._queue:
            QTimer.singleShot(self._delay_ms, self._next_register)
        else:
            self._finish_register(ok and self._failed == 0)

    def _stop_register(self) -> None:
        self._registering = False
        self._queue.clear()
        _set_status(self.status, "ثبت متوقف شد.", "muted")
        self._sync_buttons()

    def _finish_register(self, success: bool | None = None) -> None:
        self._registering = False
        self._queue.clear()
        self._active = None
        self.refresh()
        self._sync_buttons()
        if success is not None:
            if success:
                _set_status(self.status, "ثبت همه شماره‌ها در روبیکا تمام شد.", "success")
            else:
                _set_status(
                    self.status,
                    f"ثبت تمام شد؛ {self._failed} شماره ثبت نشد. جزئیات در گزارش‌هاست.",
                    "warning",
                )


class CategoriesTab(QWidget):
    """Named groups whose members may be a number, an id or a name."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self._contact_map: dict[str, PhoneEntry] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        layout.addWidget(
            hint_label(
                "دسته‌بندی فقط یک گروه است؛ پیامی نمی‌فرستد. برای هر دسته می‌توانید "
                "شماره، آیدی روبیکا یا نام مخاطب را وارد کنید."
            )
        )

        category_card = Card("دسته‌ها")
        row = QHBoxLayout()
        row.setSpacing(8)
        self.category_combo = QComboBox()
        self.category_combo.currentIndexChanged.connect(self._on_category_changed)
        self.new_title = QLineEdit()
        self.new_title.setPlaceholderText("نام دسته جدید")
        create_button = make_button("ساختن دسته", "primary")
        create_button.clicked.connect(self._create_category)
        delete_button = make_button("حذف دسته", "danger")
        delete_button.clicked.connect(self._delete_category)
        row.addWidget(QLabel("دسته فعال:"))
        row.addWidget(self.category_combo, 1)
        row.addWidget(delete_button)
        category_card.body.addLayout(row)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        row2.addWidget(self.new_title, 1)
        row2.addWidget(create_button)
        category_card.body.addLayout(row2)
        layout.addWidget(category_card)

        member_card = Card("افزودن عضو به دسته")
        row3 = QHBoxLayout()
        row3.setSpacing(8)
        self.value_input = QLineEdit()
        self.value_input.setPlaceholderText("شماره، آیدی یا نام (از لیست کشویی انتخاب کنید)")
        self.value_input.setClearButtonEnabled(True)
        self._completer_model = QStringListModel(self)
        self.completer = QCompleter(self._completer_model, self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.completer.setCompletionMode(QCompleter.PopupCompletion)
        self.completer.setMaxVisibleItems(12)
        self.completer.activated.connect(self._on_contact_picked)
        self.value_input.setCompleter(self.completer)
        self.label_input = QLineEdit()
        self.label_input.setPlaceholderText("برچسب (اختیاری)")
        add_button = make_button("افزودن عضو")
        add_button.clicked.connect(self._add_member)
        row3.addWidget(self.value_input, 1)
        row3.addWidget(self.label_input, 1)
        row3.addWidget(add_button)
        member_card.body.addLayout(row3)
        layout.addWidget(member_card)

        self.table = make_table(["مقدار", "برچسب", "نوع"], stretch_column=0)
        layout.addWidget(self.table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        remove_button = make_button("حذف عضو انتخاب‌شده")
        remove_button.clicked.connect(self._delete_member)
        self.count_label = _status_label()
        actions.addWidget(remove_button)
        actions.addStretch(1)
        actions.addWidget(self.count_label)
        layout.addLayout(actions)

        self.status = _status_label()
        layout.addWidget(self.status)

        self.refresh()

    # ----------------------------------------------------------- suggestions
    def refresh_contacts(self) -> None:
        """Fill the drop-down under the value box with the saved contacts."""
        entries = self.ctx.store.phones()
        items: list[str] = []
        mapping: dict[str, PhoneEntry] = {}
        for entry in entries:
            name = entry.name.strip()
            if not name:
                continue
            text = f"{name} — {entry.phone}"
            items.append(text)
            mapping[text] = entry
        self._contact_map = mapping
        self._completer_model.setStringList(items)
        self.completer.setCompletionPrefix(self.value_input.text())

    def _on_contact_picked(self, value: object = None) -> None:
        if hasattr(value, "data"):  # a QModelIndex from a different signal overload
            value = value.data()
        text = str(value or "")
        entry = self._contact_map.get(text)
        if entry is None:
            return
        self.value_input.setText(entry.phone)
        if not self.label_input.text().strip():
            self.label_input.setText(entry.name.strip())
        self.status.setText("")

    # ------------------------------------------------------------------ state
    def current_category(self) -> Category | None:
        category_id = self.category_combo.currentData()
        if not category_id:
            return None
        return self.ctx.store.category(str(category_id))

    def refresh(self) -> None:
        self.refresh_contacts()
        categories = self.ctx.store.categories()
        selected = self.category_combo.currentData()
        self.category_combo.blockSignals(True)
        self.category_combo.clear()
        for category in categories:
            self.category_combo.addItem(f"{category.title} ({len(category.members)})", category.id)
        if selected:
            index = self.category_combo.findData(selected)
            if index >= 0:
                self.category_combo.setCurrentIndex(index)
        self.category_combo.blockSignals(False)
        self._fill_members()

    def _on_category_changed(self, _index: int) -> None:
        self._fill_members()

    def _fill_members(self) -> None:
        category = self.current_category()
        members = category.members if category else []
        self.table.setRowCount(len(members))
        for row, member in enumerate(members):
            values = [member.value, member.label or "—", KINDS.get(member.kind, member.kind)]
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if column == 0:
                    item.setData(Qt.UserRole, member.id)
                self.table.setItem(row, column, item)
        if category:
            self.count_label.setText(f"{len(members)} عضو در دسته «{category.title}»")
        else:
            self.count_label.setText("هنوز دسته‌ای نساخته‌اید")

    # ------------------------------------------------------------------ edits
    def _create_category(self) -> None:
        try:
            category = self.ctx.store.add_category(self.new_title.text())
        except ValueError as exc:
            _set_status(self.status, str(exc), "danger")
            return
        self.new_title.clear()
        self.refresh()
        self.category_combo.setCurrentIndex(self.category_combo.findData(category.id))
        _set_status(self.status, f"دسته «{category.title}» ساخته شد.", "success")

    def _delete_category(self) -> None:
        category = self.current_category()
        if category is None:
            _set_status(self.status, "اول یک دسته انتخاب کنید.", "danger")
            return
        self.ctx.store.delete_category(category.id)
        self.refresh()
        _set_status(self.status, f"دسته «{category.title}» حذف شد.", "muted")

    def _add_member(self) -> None:
        category = self.current_category()
        if category is None:
            _set_status(self.status, "اول یک دسته بسازید یا انتخاب کنید.", "danger")
            return
        try:
            member = self.ctx.store.add_member(
                category.id, self.value_input.text(), self.label_input.text()
            )
        except ValueError as exc:
            _set_status(self.status, str(exc), "danger")
            return
        self.value_input.clear()
        self.label_input.clear()
        self.refresh()
        _set_status(self.status, f"{member.title} به دسته اضافه شد.", "success")

    def _delete_member(self) -> None:
        category = self.current_category()
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if category is None or not rows:
            _set_status(self.status, "اول یک عضو را در جدول انتخاب کنید.", "danger")
            return
        item = self.table.item(rows[0].row(), 0)
        member_id = item.data(Qt.UserRole) if item is not None else None
        if member_id and self.ctx.store.delete_member(category.id, str(member_id)):
            self.refresh()
            _set_status(self.status, "عضو حذف شد.", "muted")


class BroadcastTab(QWidget):
    """Text, delay, one category, and a start/stop button."""

    def __init__(
        self, ctx: AppContext, browser: RubikaBrowser, parent: QWidget | None = None
    ):
        super().__init__(parent)
        self.ctx = ctx
        self.browser = browser
        self.runner = BroadcastRunner(browser, self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        layout.addWidget(
            notice_label(
                "ارسال فقط برای مخاطبان دسته‌ای است که خودتان ساخته‌اید. هر پیام در "
                "همان مرورگر باز می‌شود و با فاصله زمانی ارسال می‌شود. با دکمه توقف، "
                "ارسال بعد از پیام جاری متوقف می‌شود."
            )
        )

        card = Card("تنظیم ارسال")
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText("متن پیام…")
        self.text_edit.setMinimumHeight(110)
        card.body.addWidget(self.text_edit)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.category_combo = QComboBox()
        refresh_categories = make_button("به‌روزرسانی دسته‌ها")
        refresh_categories.clicked.connect(self.refresh_categories)
        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(MIN_DELAY, 3600)
        self.delay_spin.setValue(60)
        self.delay_spin.setSuffix(" ثانیه")
        self.delay_spin.setFixedWidth(140)
        row.addWidget(QLabel("دسته:"))
        row.addWidget(self.category_combo, 1)
        row.addWidget(refresh_categories)
        row.addSpacing(12)
        row.addWidget(QLabel("فاصله بین پیام‌ها:"))
        row.addWidget(self.delay_spin)
        card.body.addLayout(row)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.start_button = make_button("شروع ارسال", "primary")
        self.start_button.clicked.connect(self._start)
        self.stop_button = make_button("توقف", "danger")
        self.stop_button.clicked.connect(self._stop)
        self.stop_button.setEnabled(False)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress_label = _status_label("آماده")
        actions.addWidget(self.start_button)
        actions.addWidget(self.stop_button)
        actions.addWidget(self.progress, 1)
        actions.addWidget(self.progress_label)
        card.body.addLayout(actions)
        layout.addWidget(card)

        self.log_list = QListWidget()
        layout.addWidget(self.log_list, 1)

        self.runner.progress.connect(self._on_progress)
        self.runner.item_done.connect(self._on_item)
        self.runner.finished.connect(self._on_finished)

        self.refresh_categories()

    # ------------------------------------------------------------------ state
    def is_running(self) -> bool:
        return self.runner.is_running()

    def shutdown(self) -> None:
        self.runner.stop()

    def refresh_categories(self) -> None:
        selected = self.category_combo.currentData()
        self.category_combo.clear()
        for category in self.ctx.store.categories():
            self.category_combo.addItem(category.title, category.id)
        if selected:
            index = self.category_combo.findData(selected)
            if index >= 0:
                self.category_combo.setCurrentIndex(index)

    # ---------------------------------------------------------------- control
    def _start(self) -> None:
        category_id = self.category_combo.currentData()
        if not category_id:
            _set_status(self.progress_label, "اول یک دسته انتخاب کنید.", "danger")
            return
        targets = self.ctx.store.targets(str(category_id))
        try:
            self.runner.start(targets, self.text_edit.toPlainText(), self.delay_spin.value())
        except ValueError as exc:
            _set_status(self.progress_label, str(exc), "danger")
            return
        self.log_list.clear()
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        _set_status(
            self.progress_label,
            f"ارسال به {len(targets)} مخاطب با فاصله {self.delay_spin.value()} ثانیه",
            "info",
        )
        self.ctx.log.log("INFO", "ارسال گروهی شروع شد", targets=len(targets))

    def _stop(self) -> None:
        self.runner.stop()
        _set_status(self.progress_label, "توقف بعد از پیام جاری…", "warning")

    def _on_progress(self, done: int, total: int) -> None:
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)

    def _on_item(self, target: str, ok: bool, detail: str) -> None:
        mark = "✓" if ok else "✗"
        self.log_list.addItem(f"{mark} {target} — {detail}")
        self.ctx.log.log("SUCCESS" if ok else "ERROR", detail or "ارسال", target=target)
        _set_status(self.progress_label, f"{self.runner.done} از {self.runner.total}", "muted")

    def _on_finished(self, completed: bool) -> None:
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        if completed:
            _set_status(self.progress_label, "ارسال کامل شد.", "success")
        else:
            _set_status(self.progress_label, "ارسال متوقف شد.", "warning")


class WorkflowTab(QWidget):
    """Shows the contact registration steps and lets the user edit each one."""

    pick_requested = Signal(str)  # step id that should get a picked CSS selector

    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self._steps: list[WorkflowStep] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        layout.addWidget(
            hint_label(
                "این مراحل هنگام «ثبت در روبیکا» به ترتیب انجام می‌شوند. روی هر مرحله در جدول "
                "کلیک کنید تا در کادر پایین ببینید و اصلاحش کنید. اگر مرحله‌ای در روبیکا عوض شد "
                "(مثلاً متن منو یا متن دکمه)، همان را اینجا تغییر دهید یا مرحله را غیرفعال کنید. "
                "اگر نمی‌دانید انتخابگر CSS چیست، مرحله را انتخاب کنید و دکمه «انتخاب المان از "
                "صفحه» را بزنید؛ برنامه به صفحه روبیکا می‌رود. در صفحه با کلیک چپ عادی جابه‌جا "
                "شوید و روی همان المانی که باید زده شود کلیک راست کنید؛ از منو اکشن آن را انتخاب "
                "کنید تا انتخابگر و اکشن خودکار در همین مرحله ذخیره شود. "
                "کلیک‌ها با موس واقعی در برنامه انجام می‌شوند و حلقه نارنجی جای کلیک را نشان می‌دهد."
            )
        )

        self.table = make_table(
            ["مرحله", "انتخابگر یا مقدار", "فعال"], stretch_column=1
        )
        self.table.itemSelectionChanged.connect(self._on_select)
        layout.addWidget(self.table, 1)

        card = Card("ویرایش مرحله انتخاب‌شده")
        self.editor_title = QLabel("روی یک مرحله در جدول بالا کلیک کنید.")
        self.editor_title.setWordWrap(True)
        card.body.addWidget(self.editor_title)
        self.editor_hint = hint_label("")
        card.body.addWidget(self.editor_hint)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("مقدار:"))
        self.value_input = QLineEdit()
        self.value_input.setPlaceholderText("مثلاً: پیام جدید یا یک انتخابگر CSS مثل button.fab")
        row.addWidget(self.value_input, 1)
        self.enabled_check = QCheckBox("این مرحله انجام شود")
        row.addWidget(self.enabled_check)
        card.body.addLayout(row)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(8)
        pick_row.addWidget(QLabel("انتخابگر CSS:"))
        self.selector_input = QLineEdit()
        self.selector_input.setLayoutDirection(Qt.LeftToRight)
        self.selector_input.setPlaceholderText(
            "با دکمه «انتخاب المان از صفحه» پر می‌شود؛ یا خودتان CSS بنویسید"
        )
        self.pick_button = make_button(
            "انتخاب المان از صفحه (Select / Inspect)",
            "primary",
            "به صفحه روبیکا می‌رویم. در صفحه با کلیک چپ عادی جابه‌جا شوید، روی المان مورد نظر "
            "کلیک راست کنید و اکشن را از منو انتخاب کنید تا انتخابگر و اکشن در همین مرحله ذخیره شود.",
        )
        self.pick_button.clicked.connect(self._start_pick)
        pick_row.addWidget(self.selector_input, 1)
        pick_row.addWidget(self.pick_button)
        card.body.addLayout(pick_row)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.save_button = make_button("ذخیره تغییرات", "primary")
        self.save_button.clicked.connect(self._save_selected)
        self.reset_button = make_button("بازگشت به پیش‌فرض", "ghost")
        self.reset_button.clicked.connect(self._reset)
        self.status = _status_label()
        actions.addWidget(self.save_button)
        actions.addWidget(self.reset_button)
        actions.addStretch(1)
        actions.addWidget(self.status)
        card.body.addLayout(actions)
        layout.addWidget(card)

        self._set_editor_enabled(False)
        self.refresh()

    # ------------------------------------------------------------------ table
    def refresh(self) -> None:
        selected = self._selected_id()
        self._steps = self.ctx.workflow.steps()
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._steps))
        for row, step in enumerate(self._steps):
            values = [step.title, step.selector or step.value or "— (خودکار)", "بله" if step.enabled else "خیر"]
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if column == 0:
                    item.setData(Qt.UserRole, step.id)
                self.table.setItem(row, column, item)
            if selected and step.id == selected:
                self.table.selectRow(row)
        self.table.blockSignals(False)
        if selected:
            self._load_editor(selected)
        else:
            self._set_editor_enabled(False)
            self.editor_title.setText("روی یک مرحله در جدول بالا کلیک کنید.")
            self.editor_hint.setText("")

    def _selected_id(self) -> str | None:
        items = self.table.selectedItems()
        if not items:
            return None
        first = self.table.item(items[0].row(), 0)
        return first.data(Qt.UserRole) if first is not None else None

    def _find_step(self, step_id: str | None) -> WorkflowStep | None:
        if not step_id:
            return None
        return next((step for step in self._steps if step.id == step_id), None)

    # ----------------------------------------------------------------- editor
    def _on_select(self) -> None:
        self._load_editor(self._selected_id())

    def _load_editor(self, step_id: str | None) -> None:
        step = self._find_step(step_id)
        if step is None:
            self._set_editor_enabled(False)
            return
        self.editor_title.setText(step.title)
        hint = step.hint
        action_label = ACTION_LABELS.get(step.action)
        if action_label and step.action != "fill_form":
            hint = (hint + "\n" if hint else "") + f"اکشن فعلی: {action_label}"
        self.editor_hint.setText(hint)
        self.value_input.setText(step.value)
        self.selector_input.setText(step.selector)
        self.enabled_check.setChecked(step.enabled)
        editable = step.action != "fill_form"
        self.value_input.setEnabled(editable)
        self.selector_input.setEnabled(editable)
        self.pick_button.setEnabled(editable)
        if not editable:
            self.value_input.setPlaceholderText("این مرحله خودکار است و مقدار ندارد")
            self.selector_input.setPlaceholderText("این مرحله خودکار است و انتخابگر ندارد")
        else:
            self.value_input.setPlaceholderText(
                "مثلاً: پیام جدید یا یک انتخابگر CSS مثل button.fab"
            )
            self.selector_input.setPlaceholderText(
                "با دکمه «انتخاب المان از صفحه» پر می‌شود؛ یا خودتان CSS بنویسید"
            )
        self.save_button.setEnabled(True)
        self.status.setText("")

    def _set_editor_enabled(self, enabled: bool) -> None:
        self.value_input.setEnabled(enabled)
        self.selector_input.setEnabled(enabled)
        self.pick_button.setEnabled(enabled)
        self.enabled_check.setEnabled(enabled)
        self.save_button.setEnabled(enabled)

    def _save_selected(self) -> None:
        step = self._find_step(self._selected_id())
        if step is None:
            _set_status(self.status, "اول یک مرحله را در جدول انتخاب کنید.", "danger")
            return
        if step.action != "fill_form":
            step.value = self.value_input.text().strip()
            step.selector = self.selector_input.text().strip()
        step.enabled = self.enabled_check.isChecked()
        self.ctx.workflow.save(self._steps)
        self.refresh()
        _set_status(self.status, f"مرحله «{step.title}» ذخیره شد.", "success")

    # ----------------------------------------------------------- pick element
    def _start_pick(self, _checked: bool = False) -> None:
        step = self._find_step(self._selected_id())
        if step is None:
            _set_status(self.status, "اول یک مرحله را در جدول انتخاب کنید.", "danger")
            return
        if step.action == "fill_form":
            _set_status(self.status, "این مرحله خودکار است و انتخابگر لازم ندارد.", "danger")
            return
        _set_status(
            self.status,
            "به صفحه روبیکا می‌رویم. با کلیک چپ عادی در صفحه جابه‌جا شوید، روی المان مورد نظر "
            "کلیک راست کنید و اکشن را از منو انتخاب کنید (Esc = لغو).",
            "info",
        )
        self.pick_requested.emit(step.id)

    def apply_pick(self, step_id: str, selector: str, action: str = "") -> None:
        """Save the selector and action that the user picked from the Rubika page."""
        self.refresh()
        self._select_step(step_id)
        step = self._find_step(step_id)
        if step is None:
            return
        step.selector = selector
        if action in CLICK_ACTIONS:
            step.action = action
        self.ctx.workflow.save(self._steps)
        self.refresh()
        self._select_step(step_id)
        self._load_editor(step_id)
        step = self._find_step(step_id)
        title = step.title if step else ""
        action_label = ACTION_LABELS.get(action or (step.action if step else ""), "")
        action_text = f" با اکشن «{action_label}»" if action_label else ""
        _set_status(
            self.status,
            f"انتخابگر «{selector}»{action_text} برای مرحله «{title}» ذخیره شد؛ از این به بعد همان المان کلیک می‌شود.",
            "success",
        )

    def pick_cancelled(self, step_id: str, detail: str = "") -> None:
        self.refresh()
        self._select_step(step_id)
        self._load_editor(step_id)
        _set_status(self.status, detail or "انتخاب المان لغو شد.", "warning")

    def _select_step(self, step_id: str) -> None:
        for row, step in enumerate(self._steps):
            if step.id == step_id:
                self.table.blockSignals(True)
                self.table.selectRow(row)
                self.table.blockSignals(False)
                break

    def _reset(self) -> None:
        self._steps = self.ctx.workflow.reset()
        self.refresh()
        _set_status(self.status, "مراحل به حالت پیش‌فرض برگشت.", "muted")


class AutomationPage(QWidget):
    """Gear panel: the tools, in tabs."""

    browser_requested = Signal()
    pick_requested = Signal(str)

    def __init__(self, ctx: AppContext, browser: RubikaBrowser, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 16)
        layout.setSpacing(10)

        title = QLabel("ابزارهای اتوماسیون روبیکا")
        title.setObjectName("h1")
        subtitle = QLabel(
            "این ابزارها روی همان صفحه روبیکا در برنامه کار می‌کنند؛ روند کار جلو چشمتان است."
        )
        subtitle.setObjectName("muted")
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.tabs = QTabWidget()
        self.phone_tab = PhoneListTab(ctx, browser)
        self.phone_tab.view_browser.connect(self._show_browser)
        self.phone_tab.open_workflow.connect(self._show_workflow)
        self.phone_tab.contacts_imported.connect(self._on_contacts_imported)
        self.category_tab = CategoriesTab(ctx)
        self.broadcast_tab = BroadcastTab(ctx, browser)
        self.workflow_tab = WorkflowTab(ctx)
        self.workflow_tab.pick_requested.connect(self.pick_requested.emit)
        self.tabs.addTab(self.phone_tab, "لیست شماره‌ها")
        self.tabs.addTab(self.category_tab, "دسته‌بندی‌ها")
        self.tabs.addTab(self.broadcast_tab, "ارسال گروهی")
        self.tabs.addTab(self.workflow_tab, "ورک‌فلو ثبت مخاطب")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        layout.addWidget(self.tabs, 1)

    def refresh(self) -> None:
        self.phone_tab.refresh()
        self.category_tab.refresh()
        self.broadcast_tab.refresh_categories()
        self.workflow_tab.refresh()

    def _on_tab_changed(self, _index: int) -> None:
        self.refresh()

    def _show_browser(self) -> None:
        self.browser_requested.emit()

    def _show_workflow(self) -> None:
        self.tabs.setCurrentWidget(self.workflow_tab)
        self.workflow_tab.refresh()

    def _on_contacts_imported(self) -> None:
        self.category_tab.refresh()
        self.broadcast_tab.refresh_categories()

    def shutdown(self) -> None:
        self.phone_tab._stop_register()  # noqa: SLF001 - stop the queue on close
        self.broadcast_tab.shutdown()
