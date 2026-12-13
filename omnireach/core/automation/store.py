"""Number list and categories, saved in one JSON file.

Two separate tools:

* the number list: name + phone number, filled by the user, and registered
  in the Rubika contacts one by one;
* the categories: named groups whose members may be a phone number, a
  Rubika id or a name.  A send job works on one category.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..phone import normalize_phone
from ..storage import JsonStore

KINDS = {"phone": "شماره", "id": "آیدی", "name": "نام"}

_ID_RE = re.compile(r"^[A-Za-z0-9_.\-]{5,64}$")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


def detect_kind(value: str) -> str:
    """Guess what the user typed: a phone number, an id or a name."""
    text = (value or "").strip()
    if normalize_phone(text):
        return "phone"
    if _ID_RE.match(text):
        return "id"
    return "name"


@dataclass
class PhoneEntry:
    """One row of the number list."""

    name: str
    phone: str
    registered: bool = False
    registered_at: str | None = None
    id: str = field(default_factory=_new_id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "phone": self.phone,
            "registered": self.registered,
            "registered_at": self.registered_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PhoneEntry":
        return cls(
            id=str(data.get("id") or _new_id()),
            name=str(data.get("name", "")),
            phone=str(data.get("phone", "")),
            registered=bool(data.get("registered", False)),
            registered_at=data.get("registered_at"),
        )


@dataclass
class CategoryMember:
    """One member of a category."""

    value: str
    label: str = ""
    kind: str = "phone"
    id: str = field(default_factory=_new_id)

    @property
    def title(self) -> str:
        return self.label.strip() or self.value

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "value": self.value, "label": self.label, "kind": self.kind}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CategoryMember":
        value = str(data.get("value", ""))
        return cls(
            id=str(data.get("id") or _new_id()),
            value=value,
            label=str(data.get("label", "")),
            kind=str(data.get("kind") or detect_kind(value)),
        )


@dataclass
class Category:
    """A named group of recipients."""

    title: str
    id: str = field(default_factory=_new_id)
    members: list[CategoryMember] = field(default_factory=list)
    created_at: str = field(default_factory=_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "created_at": self.created_at,
            "members": [member.to_dict() for member in self.members],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Category":
        return cls(
            id=str(data.get("id") or _new_id()),
            title=str(data.get("title", "")),
            created_at=str(data.get("created_at") or _now_iso()),
            members=[CategoryMember.from_dict(item) for item in data.get("members", [])],
        )


class AutomationStore:
    """Reads and writes the number list and the categories."""

    def __init__(self, path: Path):
        self._store = JsonStore(
            path, lambda: {"version": 1, "phones": [], "categories": []}
        )

    # ------------------------------------------------------------ number list
    def phones(self) -> list[PhoneEntry]:
        return [PhoneEntry.from_dict(item) for item in self._store.data.get("phones", [])]

    def pending_phones(self) -> list[PhoneEntry]:
        return [entry for entry in self.phones() if not entry.registered]

    def add_phone(self, name: str, phone: str) -> PhoneEntry:
        """Add one number.  Raises ``ValueError`` on bad or duplicate input."""
        canonical = normalize_phone(phone)
        if not canonical:
            raise ValueError("شماره موبایل معتبر نیست. نمونه درست: 09121234567")
        entries = self.phones()
        if any(entry.phone == canonical for entry in entries):
            raise ValueError("این شماره قبلاً در لیست است.")
        entry = PhoneEntry(name=(name or "").strip(), phone=canonical)
        entries.append(entry)
        self._save_phones(entries)
        return entry

    def delete_phone(self, entry_id: str) -> bool:
        entries = self.phones()
        remaining = [entry for entry in entries if entry.id != entry_id]
        if len(remaining) == len(entries):
            return False
        self._save_phones(remaining)
        return True

    def mark_registered(self, entry_id: str) -> None:
        entries = self.phones()
        for entry in entries:
            if entry.id == entry_id:
                entry.registered = True
                entry.registered_at = _now_iso()
                self._save_phones(entries)
                return

    def _save_phones(self, entries: list[PhoneEntry]) -> None:
        self._store.data["phones"] = [entry.to_dict() for entry in entries]
        self._store.save()

    # -------------------------------------------------------------- categories
    def categories(self) -> list[Category]:
        return [Category.from_dict(item) for item in self._store.data.get("categories", [])]

    def category(self, category_id: str) -> Category | None:
        return next((item for item in self.categories() if item.id == category_id), None)

    def add_category(self, title: str) -> Category:
        title = (title or "").strip()
        if len(title) < 2:
            raise ValueError("نام دسته باید حداقل دو حرف باشد.")
        categories = self.categories()
        if any(item.title == title for item in categories):
            raise ValueError("دسته‌ای با همین نام وجود دارد.")
        category = Category(title=title)
        categories.append(category)
        self._save_categories(categories)
        return category

    def delete_category(self, category_id: str) -> bool:
        categories = self.categories()
        remaining = [item for item in categories if item.id != category_id]
        if len(remaining) == len(categories):
            return False
        self._save_categories(remaining)
        return True

    def add_member(self, category_id: str, value: str, label: str = "") -> CategoryMember:
        """Add one member to a category.  Raises ``ValueError``."""
        value = (value or "").strip()
        if not value:
            raise ValueError("شماره، آیدی یا نام را وارد کنید.")
        categories = self.categories()
        category = next((item for item in categories if item.id == category_id), None)
        if category is None:
            raise ValueError("دسته پیدا نشد.")
        kind = detect_kind(value)
        if kind == "phone":
            value = normalize_phone(value) or value
        if any(member.value == value for member in category.members):
            raise ValueError("این مورد قبلاً در همین دسته هست.")
        member = CategoryMember(value=value, label=(label or "").strip(), kind=kind)
        category.members.append(member)
        self._save_categories(categories)
        return member

    def delete_member(self, category_id: str, member_id: str) -> bool:
        categories = self.categories()
        for category in categories:
            if category.id != category_id:
                continue
            before = len(category.members)
            category.members = [item for item in category.members if item.id != member_id]
            if len(category.members) != before:
                self._save_categories(categories)
                return True
        return False

    def targets(self, category_id: str) -> list[str]:
        """Delivery targets of one category, without duplicates."""
        category = self.category(category_id)
        if category is None:
            return []
        seen: set[str] = set()
        targets: list[str] = []
        for member in category.members:
            if member.value in seen:
                continue
            seen.add(member.value)
            targets.append(member.value)
        return targets

    def _save_categories(self, categories: list[Category]) -> None:
        self._store.data["categories"] = [item.to_dict() for item in categories]
        self._store.save()
