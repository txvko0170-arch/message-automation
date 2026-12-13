"""Campaign engine: sends a text to many contacts with a random delay.

The engine has no GUI dependency.  It runs in a worker thread and
reports each result through callbacks, so the UI stays responsive.
Delays exist to respect provider limits and to spread the load - they
are not a way to bypass anti-spam limits.
"""

from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass
from typing import Callable, Iterable

from .logs import LogService
from .models import CampaignRun, CampaignStats, Contact, Consent, SendRecord, SendStatus, utc_now_iso
from .transport import Transport, TransportError


@dataclass
class CampaignConfig:
    """Input of one campaign."""

    text: str
    min_delay: float = 10.0
    max_delay: float = 20.0

    def validate(self) -> str | None:
        """Return an error message, or ``None`` when the config is usable."""
        if not self.text.strip():
            return "متن پیام خالی است."
        if self.min_delay < 0 or self.max_delay < 0:
            return "فاصله زمانی نمی‌تواند منفی باشد."
        if self.max_delay < self.min_delay:
            return "حداکثر فاصله زمانی باید بزرگ‌تر یا مساوی حداقل باشد."
        return None


def skip_reason(contact: Contact, transport: Transport | None = None) -> str | None:
    """Why a contact must not receive a message, or ``None`` if it can."""
    if contact.consent is Consent.REVOKED:
        return "مخاطب از دریافت پیام انصراف داده است."
    if contact.consent is not Consent.GRANTED:
        return "رضایت مخاطب ثبت نشده است."
    if transport is not None and transport.supports_phone_numbers:
        # The personal-account channel finds the chat by phone number.
        if not contact.phone.strip():
            return "شماره مخاطب ثبت نشده است."
        return None
    if not contact.chat_id.strip():
        return "شناسه چت ثبت نشده است؛ مخاطب باید ابتدا بات را در روبیکا استارت کند."
    return None


def address_of(contact: Contact, transport: Transport) -> str:
    """The value the channel needs to reach the contact."""
    return contact.phone if transport.supports_phone_numbers else contact.chat_id


class CampaignEngine:
    """Sequential sender with a stop switch and a random delay window."""

    def __init__(
        self,
        transport: Transport,
        logger: LogService | None = None,
        sleeper: Callable[[float], None] | None = None,
        jitter: Callable[[float, float], float] | None = None,
    ):
        self._transport = transport
        self._log = logger
        self._sleep = sleeper or time.sleep
        self._jitter = jitter or random.uniform

    # ------------------------------------------------------------------ delay
    def wait(self, seconds: float, stop_event: threading.Event | None) -> None:
        """Sleep in small slices so a stop request reacts quickly."""
        remaining = max(0.0, seconds)
        while remaining > 0:
            if stop_event is not None and stop_event.is_set():
                return
            slice_ = min(0.1, remaining)
            self._sleep(slice_)
            remaining -= slice_

    # -------------------------------------------------------------------- run
    def run(
        self,
        contacts: Iterable[Contact],
        config: CampaignConfig,
        stop_event: threading.Event | None = None,
        on_result: Callable[[SendRecord], None] | None = None,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> CampaignRun:
        """Send ``config.text`` to every eligible contact.

        Each attempt produces one :class:`SendRecord`; nothing here writes
        contact data, so the caller owns persistence.
        """
        problem = config.validate()
        if problem:
            raise ValueError(problem)

        if not config.min_delay and not config.max_delay:
            # A zero delay would hammer the provider; keep one second minimum.
            config = CampaignConfig(config.text, 1.0, 1.0)

        targets = list(contacts)
        run = CampaignRun(stats=CampaignStats(total=len(targets)))
        last_index = len(targets) - 1

        for index, contact in enumerate(targets):
            if stop_event is not None and stop_event.is_set():
                run.stats.aborted = True
                break

            reason = skip_reason(contact, self._transport)
            if reason:
                record = SendRecord(
                    phone=contact.phone,
                    status=SendStatus.SKIPPED,
                    chat_id=contact.chat_id,
                    contact_name=contact.name,
                    contact_id=contact.id,
                    error=reason,
                )
                run.stats.skipped += 1
            else:
                try:
                    message_id = self._transport.send_text(address_of(contact, self._transport), config.text)
                    record = SendRecord(
                        phone=contact.phone,
                        status=SendStatus.SENT,
                        chat_id=contact.chat_id,
                        contact_name=contact.name,
                        contact_id=contact.id,
                        message_id=message_id,
                    )
                    run.stats.sent += 1
                except TransportError as exc:
                    record = SendRecord(
                        phone=contact.phone,
                        status=SendStatus.FAILED,
                        chat_id=contact.chat_id,
                        contact_name=contact.name,
                        contact_id=contact.id,
                        error=str(exc),
                    )
                    run.stats.failed += 1
                except Exception as exc:  # noqa: BLE001 - never kill the campaign
                    record = SendRecord(
                        phone=contact.phone,
                        status=SendStatus.FAILED,
                        chat_id=contact.chat_id,
                        contact_name=contact.name,
                        contact_id=contact.id,
                        error=f"خطای پیش‌بینی‌نشده: {exc}",
                    )
                    run.stats.failed += 1

            run.records.append(record)
            if self._log:
                self._log.log_result(record)
            if on_result:
                on_result(record)
            if on_progress:
                on_progress(index + 1, len(targets))

            # Random delay between two attempts, never after the last one.
            if index < last_index:
                delay = self._jitter(config.min_delay, config.max_delay)
                self.wait(delay, stop_event)

        if stop_event is not None and stop_event.is_set():
            run.stats.aborted = True
        run.finished_at = utc_now_iso()
        return run
