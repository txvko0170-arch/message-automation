import csv

from openpyxl import Workbook

from omnireach.core.contacts import ContactRepository, parse_consent
from omnireach.core.importers import ImportedRow, parse_contact_file
from omnireach.core.models import Consent


def make_repo(tmp_path):
    return ContactRepository(tmp_path / "contacts.json")


def test_add_deduplicate_and_delete(tmp_path):
    repo = make_repo(tmp_path)
    contact = repo.add("09121234567", name="علی", consent=Consent.GRANTED)
    assert contact.phone == "09121234567"
    assert repo.count() == 1

    # Duplicate, also in a different format, is rejected.
    try:
        repo.add("+989121234567")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "قبلاً" in str(exc)

    repo.delete(contact.id)
    assert repo.count() == 0


def test_invalid_phone_rejected(tmp_path):
    repo = make_repo(tmp_path)
    try:
        repo.add("12345")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_bulk_import_dedupes_and_counts(tmp_path):
    repo = make_repo(tmp_path)
    rows = [
        ImportedRow(phone="09121234567", name="A", consent="بله"),
        ImportedRow(phone="+989121234567", name="A dup"),          # duplicate
        ImportedRow(phone="0912 765 4321", name="B", chat_id="c1"),  # valid, new format
        ImportedRow(phone="0000", name="bad"),                      # invalid
    ]
    summary = repo.add_many(rows)
    assert (summary.added, summary.duplicates, summary.invalid, summary.total) == (2, 1, 1, 4)
    assert repo.count() == 2
    assert repo.find_by_phone("09127654321").chat_id == "c1"


def test_consent_controls_recipients(tmp_path):
    repo = make_repo(tmp_path)
    granted = repo.add("09121234567", chat_id="chat-1", consent=Consent.GRANTED)
    repo.add("09127654321", consent=Consent.REVOKED)
    no_chat = repo.add("09351112233", consent=Consent.GRANTED)

    recipients = repo.recipients()
    assert [c.id for c in recipients] == [granted.id]
    assert not no_chat.can_receive

    repo.set_consent(no_chat.id, Consent.GRANTED)
    repo.update(no_chat.id, chat_id="chat-9")
    assert {c.id for c in repo.recipients()} == {granted.id, no_chat.id}

    stats = repo.stats()
    assert stats["total"] == 3 and stats["reachable"] == 2 and stats["revoked"] == 1


def test_update_rejects_phone_of_other_contact(tmp_path):
    repo = make_repo(tmp_path)
    first = repo.add("09121234567")
    repo.add("09127654321")
    try:
        repo.update(repo.find_by_phone("09127654321").id, phone="09121234567")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "دیگری" in str(exc)
    assert repo.get(first.id).phone == "09121234567"


def test_parse_consent_strings():
    assert parse_consent("yes") is Consent.GRANTED
    assert parse_consent("بله") is Consent.GRANTED
    assert parse_consent("0") is Consent.REVOKED
    assert parse_consent("") is Consent.UNKNOWN


def test_csv_import_with_header(tmp_path):
    path = tmp_path / "contacts.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["name", "phone", "chat_id", "consent"])
        writer.writerow(["سارا", "09121234567", "c-1", "yes"])
        writer.writerow(["رضا", "۰۹۱۲۷۶۵۴۳۲۱", "", ""])
        writer.writerow([])
    result = parse_contact_file(path)
    assert len(result.rows) == 2
    assert result.rows[0].chat_id == "c-1"
    assert result.rows[1].phone == "۰۹۱۲۷۶۵۴۳۲۱"

    repo = make_repo(tmp_path)
    summary = repo.add_many(result.rows)
    assert summary.added == 2
    assert repo.find_by_phone("09127654321") is not None


def test_xlsx_import_without_header(tmp_path):
    path = tmp_path / "contacts.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["09121234567", "مریم"])
    sheet.append(["02188776655", "شماره ثابت"])  # invalid format
    workbook.save(path)

    result = parse_contact_file(path)
    assert len(result.rows) == 2

    repo = make_repo(tmp_path)
    summary = repo.add_many(result.rows)
    assert summary.added == 1 and summary.invalid == 1
    assert repo.all()[0].name == "مریم"


def test_unsupported_format_raises(tmp_path):
    path = tmp_path / "notes.pdf"
    path.write_bytes(b"%PDF")
    try:
        parse_contact_file(path)
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
