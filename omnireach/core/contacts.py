"""Contact repository: CRUD, validation, de-duplication and consent."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .importers import ImportedRow
from .models import Consent, Contact, utc_now_iso
from .phone import normalize_phone
from .storage import JsonStore


@dataclass
class ImportSummary:
    """Outcome of an import or bulk add."""

    added: int = 0
    duplicates: int = 0
    invalid: int = 0
    total: int = 0
    invalid_details: list[tuple[str, str]] = field(default_factory=list)

    @property
    def message(self) -> str:
        parts = [f"{self.added} مخاطب افزوده شد"]
        if self.duplicates:
            parts.append(f"{self.duplicates} تکراری رد شد")
        if self.invalid:
            parts.append(f"{self.invalid} شماره نامعتبر بود")
        return "، ".join(parts) + "."


_CONSENT_TRUE = {"1", "yes", "y", "true", "granted", "بله", "رضایت", "دارد", "موافقت"}
_CONSENT_FALSE = {"0", "no", "n", "false", "revoked", "خیر", "لغو", "انصراف", "ندارد"}


def parse_consent(value: str) -> Consent:
    """Map a free-text cell to a :class:`Consent` value."""
    text = (value or "").strip().lower()
    if not text:
        return Consent.UNKNOWN
    if text in _CONSENT_TRUE:
        return Consent.GRANTED
    if text in _CONSENT_FALSE:
        return Consent.REVOKED
    return Consent.UNKNOWN


class ContactRepository:
    """Persists contacts and enforces one entry per phone number."""

    def __init__(self, path: Path):
        self._store = JsonStore(path, lambda: {"version": 1, "contacts": []})
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ read
    def _items(self) -> list[Contact]:
        return [Contact.from_dict(item) for item in self._store.data.get("contacts", [])]

    def all(self) -> list[Contact]:
        """All contacts, sorted by name then phone."""
        with self._lock:
            return sorted(self._items(), key=lambda c: (c.name.lower(), c.phone))

    def get(self, contact_id: str) -> Contact | None:
        with self._lock:
            for contact in self._items():
                if contact.id == contact_id:
                    return contact
        return None

    def find_by_phone(self, phone: str) -> Contact | None:
        canonical = normalize_phone(phone)
        if not canonical:
            return None
        with self._lock:
            for contact in self._items():
                if contact.phone == canonical:
                    return contact
        return None

    def count(self) -> int:
        with self._lock:
            return len(self._store.data.get("contacts", []))

    def stats(self) -> dict[str, int]:
        """Counters used by the dashboard."""
        with self._lock:
            contacts = self._items()
        granted = [c for c in contacts if c.consent is Consent.GRANTED]
        return {
            "total": len(contacts),
            "granted": len(granted),
            "revoked": sum(1 for c in contacts if c.consent is Consent.REVOKED),
            "reachable": sum(1 for c in contacts if c.can_receive),
        }

    def recipients(self, require_chat_id: bool = True) -> list[Contact]:
        """Contacts allowed to receive a message.

        ``require_chat_id=False`` is used by the personal-account channel,
        which finds the chat by phone number and needs no ``chat_id``.
        """
        if require_chat_id:
            return [c for c in self.all() if c.can_receive]
        return [c for c in self.all() if c.consent is Consent.GRANTED]

    # ----------------------------------------------------------------- write
    def _save(self, contacts: list[Contact]) -> None:
        self._store.data["contacts"] = [c.to_dict() for c in contacts]
        self._store.save()

    def add(
        self,
        phone: str,
        name: str = "",
        chat_id: str = "",
        consent: Consent = Consent.UNKNOWN,
    ) -> Contact:
        """Add one contact.  Raises ``ValueError`` on invalid or duplicate input."""
        canonical = normalize_phone(phone)
        if not canonical:
            raise ValueError("شماره موبایل معتبر نیست. نمونه درست: 09121234567")
        with self._lock:
            contacts = self._items()
            if any(c.phone == canonical for c in contacts):
                raise ValueError("این شماره قبلاً در فهرست مخاطبان است.")
            contact = Contact(
                phone=canonical,
                name=name.strip(),
                chat_id=chat_id.strip(),
                consent=consent,
            )
            contacts.append(contact)
            self._save(contacts)
            return contact

    def add_many(self, rows: Iterable[ImportedRow]) -> ImportSummary:
        """Bulk add with duplicate and format checks."""
        summary = ImportSummary()
        with self._lock:
            contacts = self._items()
            known = {c.phone for c in contacts}
            for row in rows:
                summary.total += 1
                canonical = normalize_phone(row.phone)
                if not canonical:
                    summary.invalid += 1
                    summary.invalid_details.append((row.phone, "شماره نامعتبر"))
                    continue
                if canonical in known:
                    summary.duplicates += 1
                    continue
                known.add(canonical)
                contacts.append(
                    Contact(
                        phone=canonical,
                        name=row.name.strip(),
                        chat_id=row.chat_id.strip(),
                        consent=parse_consent(row.consent),
                    )
                )
                summary.added += 1
            if summary.added:
                self._save(contacts)
        return summary

    def update(
        self,
        contact_id: str,
        *,
        phone: str | None = None,
        name: str | None = None,
        chat_id: str | None = None,
        consent: Consent | None = None,
        note: str | None = None,
    ) -> Contact:
        """Update fields of one contact.  Raises ``ValueError`` on bad data."""
        with self._lock:
            contacts = self._items()
            target = next((c for c in contacts if c.id == contact_id), None)
            if target is None:
                raise ValueError("مخاطب پیدا نشد.")

            if phone is not None:
                canonical = normalize_phone(phone)
                if not canonical:
                    raise ValueError("شماره موبایل معتبر نیست.")
                if any(c.phone == canonical and c.id != contact_id for c in contacts):
                    raise ValueError("این شماره برای مخاطب دیگری ثبت شده است.")
                target.phone = canonical
            if name is not None:
                target.name = name.strip()
            if chat_id is not None:
                target.chat_id = chat_id.strip()
            if consent is not None:
                target.consent = consent
            if note is not None:
                target.note = note.strip()
            target.updated_at = utc_now_iso()
            self._save(contacts)
            return target

    def set_consent(self, contact_id: str, consent: Consent) -> None:
        self.update(contact_id, consent=consent)

    def mark_sent(self, contact_id: str, when: str | None = None) -> None:
        """Remember the last successful delivery time."""
        with self._lock:
            contacts = self._items()
            for contact in contacts:
                if contact.id == contact_id:
                    contact.last_sent_at = when or utc_now_iso()
                    contact.updated_at = contact.last_sent_at
                    self._save(contacts)
                    return

    def delete(self, contact_id: str) -> None:
        with self._lock:
            contacts = [c for c in self._items() if c.id != contact_id]
            self._save(contacts)

    def delete_many(self, contact_ids: Iterable[str]) -> int:
        wanted = set(contact_ids)
        with self._lock:
            contacts = self._items()
            remaining = [c for c in contacts if c.id not in wanted]
            removed = len(contacts) - len(remaining)
            if removed:
                self._save(remaining)
            return removed

    def replace_all(self, contacts: list[Contact]) -> None:
        with self._lock:
            self._save(contacts)
