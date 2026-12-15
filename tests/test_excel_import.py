"""Excel template: read rows and import them into the number list/categories."""

from __future__ import annotations

import pytest
from openpyxl import Workbook

from omnireach.core.automation import AutomationStore
from omnireach.core.excel import TEMPLATE_HEADERS, make_template, read_contacts


@pytest.fixture()
def store(tmp_path):
    return AutomationStore(tmp_path / "automation.json")


def _xlsx(path, rows, headers=None):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "مخاطبین"
    sheet.append(list(headers or TEMPLATE_HEADERS))
    for row in rows:
        sheet.append(list(row))
    workbook.save(path)
    return path


def test_template_has_headers_and_no_rows(tmp_path):
    path = make_template(tmp_path / "template.xlsx")
    assert path.exists()
    assert read_contacts(path) == []


def test_template_headers_are_the_four_columns(tmp_path):
    from openpyxl import load_workbook

    path = make_template(tmp_path / "template.xlsx")
    workbook = load_workbook(path)
    sheet = workbook["مخاطبین"]
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert headers == TEMPLATE_HEADERS
    assert workbook.sheetnames == ["مخاطبین", "راهنما"]
    workbook.close()


def test_import_phones_ids_and_categories(tmp_path, store):
    path = _xlsx(
        tmp_path / "contacts.xlsx",
        [
            ("سارا", "محمدی", "مشتریان", "09121234567"),
            ("علی", "رضایی", "همکاران", "c0A1B2C3D4"),
            ("مریم", "کریمی", "مشتریان", "09351112233"),
            ("بدون", "دسته", "", "09127654321"),
            ("تکراری", "شماره", "مشتریان", "+98 912 123 4567"),
            ("", "", "مشتریان", ""),
            ("بی", "دسته", "", "c0ZZZZZZZZ"),
        ],
    )
    rows = read_contacts(path)
    assert [row.full_name for row in rows[:3]] == ["سارا محمدی", "علی رضایی", "مریم کریمی"]
    result = store.import_contacts(
        [
            {"name": r.full_name, "category": r.category, "contact": r.contact, "row": r.row}
            for r in rows
        ]
    )
    assert result["phones_added"] == 3
    assert result["phones_existing"] == 1
    assert result["members_added"] == 3
    assert result["members_existing"] == 1
    assert result["categories_created"] == 2
    assert len(result["skipped"]) == 2

    phones = {entry.phone: entry.name for entry in store.phones()}
    assert phones == {
        "09121234567": "سارا محمدی",
        "09351112233": "مریم کریمی",
        "09127654321": "بدون دسته",
    }
    categories = {item.title: item for item in store.categories()}
    assert set(categories) == {"مشتریان", "همکاران"}
    customers = {m.value: m.label for m in categories["مشتریان"].members}
    assert customers == {"09121234567": "سارا محمدی", "09351112233": "مریم کریمی"}
    coworkers = categories["همکاران"].members
    assert [(m.value, m.kind, m.label) for m in coworkers] == [
        ("c0A1B2C3D4", "id", "علی رضایی")
    ]


def test_import_handles_english_headers_and_numeric_phone(tmp_path, store):
    path = _xlsx(
        tmp_path / "english.xlsx",
        [("Reza", "Ahmadi", "VIP", 9121234567)],
        headers=["First Name", "Last Name", "Category", "Phone"],
    )
    rows = read_contacts(path)
    assert rows[0].full_name == "Reza Ahmadi"
    assert rows[0].contact == "9121234567"
    result = store.import_contacts(
        [{"name": rows[0].full_name, "category": rows[0].category, "contact": rows[0].contact, "row": rows[0].row}]
    )
    assert result["phones_added"] == 1
    assert store.phones()[0].phone == "09121234567"
    assert store.phones()[0].name == "Reza Ahmadi"


def test_import_without_header_uses_template_order(tmp_path, store):
    path = tmp_path / "noheader.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["سارا", "محمدی", "مشتریان", "09121234567"])
    workbook.save(path)
    rows = read_contacts(path)
    assert len(rows) == 1
    assert rows[0].contact == "09121234567"
    result = store.import_contacts(
        [{"name": r.full_name, "category": r.category, "contact": r.contact, "row": r.row} for r in rows]
    )
    assert result["phones_added"] == 1
    assert store.phones()[0].name == "سارا محمدی"


def test_unknown_header_row_is_skipped(tmp_path):
    path = _xlsx(
        tmp_path / "weird.xlsx",
        [("سارا", "محمدی", "مشتریان", "09121234567")],
        headers=["x", "y", "z", "w"],
    )
    rows = read_contacts(path)
    assert len(rows) == 1
    assert rows[0].contact == "09121234567"
    assert rows[0].row == 2


def test_bad_file_raises_value_error(tmp_path):
    bad = tmp_path / "notes.txt"
    bad.write_text("not excel", encoding="utf-8")
    with pytest.raises(ValueError):
        read_contacts(bad)
    with pytest.raises(ValueError):
        read_contacts(tmp_path / "missing.xlsx")
