"""Data classes shared across the app layers."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now_iso() -> str:
    """Current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Consent(str, Enum):
    """Delivery consent of a contact."""

    UNKNOWN = "unknown"
    GRANTED = "granted"
    REVOKED = "revoked"

    @property
    def label(self) -> str:
        return {
            Consent.UNKNOWN: "نامشخص",
            Consent.GRANTED: "رضایت داده",
            Consent.REVOKED: "لغو عضویت",
        }[self]


@dataclass
class Contact:
    """A recipient.  ``phone`` is canonical, ``chat_id`` comes from Rubika."""

    phone: str
    name: str = ""
    chat_id: str = ""
    consent: Consent = Consent.UNKNOWN
    note: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    last_sent_at: str | None = None

    @property
    def can_receive(self) -> bool:
        """A contact is reachable only with consent *and* a known chat."""
        return self.consent is Consent.GRANTED and bool(self.chat_id.strip())

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "phone": self.phone,
            "name": self.name,
            "chat_id": self.chat_id,
            "consent": self.consent.value,
            "note": self.note,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_sent_at": self.last_sent_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Contact":
        consent_raw = data.get("consent", Consent.UNKNOWN.value)
        try:
            consent = Consent(consent_raw)
        except ValueError:
            consent = Consent.UNKNOWN
        return cls(
            id=str(data.get("id") or uuid.uuid4().hex),
            phone=str(data.get("phone", "")),
            name=str(data.get("name", "")),
            chat_id=str(data.get("chat_id", "")),
            consent=consent,
            note=str(data.get("note", "")),
            created_at=str(data.get("created_at") or utc_now_iso()),
            updated_at=str(data.get("updated_at") or utc_now_iso()),
            last_sent_at=data.get("last_sent_at"),
        )


class SendStatus(str, Enum):
    """Result of one delivery attempt."""

    SENT = "sent"
    FAILED = "failed"
    SKIPPED = "skipped"

    @property
    def label(self) -> str:
        return {
            SendStatus.SENT: "ارسال شد",
            SendStatus.FAILED: "ناموفق",
            SendStatus.SKIPPED: "رد شد",
        }[self]


@dataclass
class SendRecord:
    """One logged delivery attempt (requirement: full audit trail)."""

    phone: str
    status: SendStatus
    chat_id: str = ""
    contact_name: str = ""
    contact_id: str = ""
    message_id: str = ""
    error: str = ""
    sent_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "phone": self.phone,
            "status": self.status.value,
            "chat_id": self.chat_id,
            "contact_name": self.contact_name,
            "contact_id": self.contact_id,
            "message_id": self.message_id,
            "error": self.error,
            "sent_at": self.sent_at,
        }


@dataclass
class CampaignStats:
    """Counters shown on the dashboard and campaign page."""

    total: int = 0
    sent: int = 0
    failed: int = 0
    skipped: int = 0
    aborted: bool = False


@dataclass
class CampaignRun:
    """Outcome of a campaign run."""

    records: list[SendRecord] = field(default_factory=list)
    stats: CampaignStats = field(default_factory=CampaignStats)
    started_at: str = field(default_factory=utc_now_iso)
    finished_at: str | None = None
