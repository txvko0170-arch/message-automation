"""Contact Excel template: write the empty template, read filled rows.

The template has four columns: نام، نام خانوادگی، دسته‌بندی،
شماره تلفن یا آیدی.  The user fills the rows, uploads the file in the app,
and the rows go to the number list (phone numbers) and to the categories
(phone numbers, Rubika ids and names).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .automation import detect_kind
from .phone import normalize_phone

TEMPLATE_HEADERS = ["نام", "نام خانوادگی", "دسته‌بندی", "شماره تلفن یا آیدی"]
TEMPLATE_FILENAME = "OmniReach-Contacts-Template.xlsx"
SHEET_TITLE = "مخاطبین"
GUIDE_TITLE = "راهنما"

_SPACE_RE = re.compile(r"[\s\u200c\u200d]+")


def _norm(value: object) -> str:
    """Normalize a header for matching: no spaces, Persian letters fixed."""
    text = str(value or "").strip().lower()
    text = text.replace("ي", "ی").replace("ك", "ک").replace("ة", "ه").replace("ۀ", "ه")
    text = text.replace("_", "").replace("-", "")
    return _SPACE_RE.sub("", text)


def _header_key(value: object) -> str:
    text = _norm(value)
    if not text:
        return ""
    if any(word in text for word in ("خانوادگی", "family", "surname", "lastname", "last")):
        return "last_name"
    if any(word in text for word in ("دسته", "گروه", "category", "group")):
        return "category"
    if any(
        word in text
        for word in (
            "شماره", "تلفن", "موبایل", "همراه", "آیدی", "ایدی", "روبیکا",
            "phone", "mobile", "tel", "contact", "id", "username", "کاربری",
        )
    ):
        return "contact"
    if any(word in text for word in ("نام", "name")):
        return "first_name"
    return ""


def _map_headers(values: list[object]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for index, value in enumerate(values):
        key = _header_key(value)
        if key and key not in mapping:
            mapping[key] = index
    return mapping


@dataclass
class ContactRow:
    """One data row of the Excel file."""

    first_name: str = ""
    last_name: str = ""
    category: str = ""
    contact: str = ""
    row: int = 0

    @property
    def full_name(self) -> str:
        return " ".join(part for part in (self.first_name, self.last_name) if part).strip()


def make_template(path: str | Path) -> Path:
    """Write an empty Excel template with the right columns and a guide sheet."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError as exc:  # pragma: no cover - dependency is in requirements
        raise ValueError("کتابخانه ساخت فایل اکسل نصب نیست.") from exc

    target = Path(path)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = SHEET_TITLE
    sheet.sheet_view.rightToLeft = True
    sheet.append(list(TEMPLATE_HEADERS))

    fill = PatternFill("solid", fgColor="2563EB")
    font = Font(bold=True, color="FFFFFF")
    for column in range(1, len(TEMPLATE_HEADERS) + 1):
        cell = sheet.cell(row=1, column=column)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for column, width in enumerate((16, 18, 18, 26), start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.freeze_panes = "A2"

    guide = workbook.create_sheet(GUIDE_TITLE)
    guide.sheet_view.rightToLeft = True
    lines = [
        "راهنمای پر کردن فایل اکسل",
        "",
        "سرستون‌های شیت «مخاطبین» را عوض نکنید و اطلاعات را از ردیف ۲ به بعد بنویسید.",
        "نام: نام کوچک مخاطب (اختیاری)",
        "نام خانوادگی: نام خانوادگی مخاطب (اختیاری)",
        "دسته‌بندی: نام گروهی که مخاطب باید در آن باشد (برای شماره اختیاری، برای آیدی لازم است)",
        "شماره تلفن یا آیدی: شماره موبایل مثل 09121234567 یا آیدی روبیکا",
        "",
        "شماره‌ها به «لیست شماره‌ها» اضافه می‌شوند و اگر دسته‌بندی داشته باشند، در آن دسته هم قرار می‌گیرند.",
        "آیدی‌ها فقط در دسته‌بندی قرار می‌گیرند؛ پس برای آیدی، ستون دسته‌بندی را پر کنید.",
        "دسته‌ای که وجود ندارد خودکار ساخته می‌شود و موردهای تکراری دوباره اضافه نمی‌شوند.",
        "",
        "نمونه ردیف‌ها:",
        "سارا | محمدی | مشتریان | 09121234567",
        "علی | رضایی | همکاران | c0A1B2C3D4",
    ]
    for line in lines:
        guide.append([line])
    guide.column_dimensions["A"].width = 100
    guide["A1"].font = Font(bold=True, size=13)

    target.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(target)
    return target


def read_contacts(path: str | Path) -> list[ContactRow]:
    """Read the data rows of a filled template.  Raises ``ValueError``."""
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover - dependency is in requirements
        raise ValueError("کتابخانه خواندن فایل اکسل نصب نیست.") from exc

    file_path = Path(path)
    if not file_path.exists():
        raise ValueError("فایل اکسل پیدا نشد.")
    if file_path.suffix.lower() not in (".xlsx", ".xlsm"):
        raise ValueError("فایل اکسل باید از نوع xlsx باشد.")
    try:
        workbook = load_workbook(filename=str(file_path), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - openpyxl raises many error types
        raise ValueError(f"فایل اکسل خوانده نشد: {exc}") from exc

    try:
        if SHEET_TITLE in workbook.sheetnames:
            sheet = workbook[SHEET_TITLE]
        else:
            sheet = workbook.worksheets[0]
        all_rows = [(index, list(row)) for index, row in enumerate(sheet.iter_rows(values_only=True), start=1)]
    finally:
        workbook.close()

    header_index = -1
    mapping: dict[str, int] = {}
    for position, (_, values) in enumerate(all_rows[:10]):
        found = _map_headers(values)
        if "contact" in found:
            header_index = position
            mapping = found
            break
    if header_index < 0:
        # No header row found: use the template column order.  If the first
        # non-empty row does not look like a contact (unknown or renamed
        # header), skip it as a header row.
        mapping = {"first_name": 0, "last_name": 1, "category": 2, "contact": 3}
        start = 0
        for position, (_, values) in enumerate(all_rows):
            if all(value is None or str(value).strip() == "" for value in values):
                continue
            contact_cell = values[3] if len(values) > 3 else None
            contact = "" if contact_cell is None else str(contact_cell).strip()
            if (
                normalize_phone(contact)
                or detect_kind(contact) == "id"
                or contact.isdigit()
            ):
                start = position
            else:
                start = position + 1
            break
    else:
        start = header_index + 1

    records: list[ContactRow] = []
    for row_no, values in all_rows[start:]:
        if all(value is None or str(value).strip() == "" for value in values):
            continue

        def cell(key: str) -> str:
            index = mapping.get(key)
            if index is None or index >= len(values):
                return ""
            value = values[index]
            if value is None:
                return ""
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            return str(value).strip()

        records.append(
            ContactRow(
                first_name=cell("first_name"),
                last_name=cell("last_name"),
                category=cell("category"),
                contact=cell("contact"),
                row=row_no,
            )
        )
    return records
