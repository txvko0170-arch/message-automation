"""CSV and Excel contact import.

Both readers return a list of :class:`ImportedRow`.  Validation and
de-duplication happen later in :class:`omnireach.core.contacts.ContactRepository`
so that every import path shares the same rules.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_PHONE_HEADERS = ("phone", "phone_number", "mobile", "number", "msisdn", "tel",
                  "شماره", "موبایل", "تلفن", "شماره موبایل", "شماره تماس")
_NAME_HEADERS = ("name", "full_name", "contact", "نام", "نام و نام خانوادگی")
_CHAT_HEADERS = ("chat_id", "chat", "شناسه چت", "چت")
_CONSENT_HEADERS = ("consent", "رضایت", "وضعیت رضایت")

MAX_IMPORT_BYTES = 10 * 1024 * 1024  # 10 MB


@dataclass
class ImportedRow:
    """One parsed line of an import file."""

    phone: str
    name: str = ""
    chat_id: str = ""
    consent: str = ""
    row_number: int = 0


@dataclass
class ParseResult:
    """Parsed rows plus lines that could not be read at all."""

    rows: list[ImportedRow] = field(default_factory=list)
    errors: list[tuple[int, str]] = field(default_factory=list)


def _match_column(headers: list[str], candidates: tuple[str, ...]) -> int | None:
    lowered = [h.strip().lower() for h in headers]
    for wanted in candidates:
        if wanted in lowered:
            return lowered.index(wanted)
    return None


def _table_to_rows(table: list[list[Any]]) -> ParseResult:
    """Build rows from a grid.

    A header line is used when it contains a known phone/name column,
    otherwise the first column is treated as the phone number.
    """
    result = ParseResult()
    if not table:
        return result

    header_row = table[0]
    headers = [str(cell or "") for cell in header_row]
    phone_col = _match_column(headers, _PHONE_HEADERS)
    name_col = _match_column(headers, _NAME_HEADERS)
    chat_col = _match_column(headers, _CHAT_HEADERS)
    consent_col = _match_column(headers, _CONSENT_HEADERS)

    has_header = phone_col is not None
    if has_header:
        phone_col = phone_col  # positional header index
        data_rows = table[1:]
        start_line = 2
    else:
        phone_col = 0
        name_col = 1 if len(headers) > 1 else None
        data_rows = table
        start_line = 1

    for offset, row in enumerate(data_rows):
        line_no = start_line + offset
        if not any(str(cell or "").strip() for cell in row):
            continue

        def cell(index: int | None) -> str:
            if index is None or index >= len(row):
                return ""
            return str(row[index] or "").strip()

        phone = cell(phone_col)
        if not phone:
            result.errors.append((line_no, "ستون شماره خالی است"))
            continue
        result.rows.append(
            ImportedRow(
                phone=phone,
                name=cell(name_col),
                chat_id=cell(chat_col),
                consent=cell(consent_col),
                row_number=line_no,
            )
        )
    return result


def parse_csv(path: Path) -> ParseResult:
    """Read a CSV file with automatic delimiter detection."""
    raw = Path(path).read_bytes()
    if len(raw) > MAX_IMPORT_BYTES:
        raise ValueError("حجم فایل بیش از ۱۰ مگابایت است.")
    text = None
    for encoding in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("کدگذاری فایل قابل خواندن نیست.")

    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel

    reader = csv.reader(text.splitlines(), dialect)
    table = [row for row in reader]
    return _table_to_rows(table)


def parse_xlsx(path: Path) -> ParseResult:
    """Read the first worksheet of an .xlsx file."""
    from openpyxl import load_workbook  # imported lazily: GUI starts faster

    workbook = load_workbook(filename=str(path), read_only=True, data_only=True)
    try:
        sheet = workbook.worksheets[0]
        table = [list(row) for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()
    return _table_to_rows(table)


def parse_contact_file(path: Path) -> ParseResult:
    """Dispatch on the file extension."""
    suffix = Path(path).suffix.lower()
    if suffix in (".csv", ".txt"):
        return parse_csv(path)
    if suffix in (".xlsx", ".xlsm"):
        return parse_xlsx(path)
    if suffix == ".xls":
        raise ValueError("فرمت قدیمی .xls پشتیبانی نمی‌شود؛ فایل را با فرمت .xlsx ذخیره کنید.")
    raise ValueError(f"فرمت فایل پشتیبانی نمی‌شود: {suffix or 'بدون پسوند'}")
