"""Tests for the personal-account (browser) channel."""

from __future__ import annotations

import threading

import pytest

from omnireach.core.account import AccountBrowser, AccountTransport, WebSelectors
from omnireach.core.account.browser import AccountError
from omnireach.core.contacts import ContactRepository
from omnireach.core.engine import CampaignConfig, CampaignEngine, skip_reason
from omnireach.core.models import Consent, Contact, SendStatus
from omnireach.core.transport import Transport


def test_default_selectors_cover_the_login_and_composer():
    selectors = WebSelectors()
    assert selectors.get("phone_input")
    assert selectors.get("composer")
    assert selectors.get("chat_row")
    assert selectors.url.startswith("https://")


def test_selectors_roundtrip_and_fallback(tmp_path):
    path = tmp_path / "selectors.json"
    selectors = WebSelectors(url="https://example.test/")
    selectors.groups["composer"] = ['div[data-test="write"]']
    selectors.save(path)

    loaded = WebSelectors.load(path)
    assert loaded.url == "https://example.test/"
    assert loaded.get("composer") == ['div[data-test="write"]']
    # A missing group falls back to the built-in candidates.
    assert loaded.get("phone_input")


def test_skip_reason_needs_phone_only_for_account_channel():
    account = AccountTransport(AccountBrowser.__new__(AccountBrowser))
    contact = Contact(phone="09121234567", consent=Consent.GRANTED)
    assert skip_reason(contact, account) is None
    assert skip_reason(contact) is not None  # bot channel still needs a chat id


class FakeTransport(Transport):
    name = "fake-account"
    supports_phone_numbers = True

    def __init__(self):
        self.targets: list[str] = []

    def get_me(self):
        return {"title": "fake"}

    def send_text(self, target: str, text: str) -> str:
        self.targets.append(target)
        return f"ok-{len(self.targets)}"


def test_engine_addresses_by_phone_on_account_channel():
    transport = FakeTransport()
    contact = Contact(phone="09121234567", consent=Consent.GRANTED)
    engine = CampaignEngine(transport, sleeper=lambda _s: None, jitter=lambda a, b: 0)
    run = engine.run([contact], CampaignConfig("سلام", 0, 0))
    assert run.stats.sent == 1
    assert transport.targets == ["09121234567"]
    assert run.records[0].status is SendStatus.SENT


def test_contacts_recipients_without_chat_id(tmp_path):
    repo = ContactRepository(tmp_path / "contacts.json")
    repo.add("09121234567", name="ali", consent=Consent.GRANTED)
    repo.add("09121111111", name="sara", consent=Consent.UNKNOWN)
    assert repo.recipients() == []
    assert [c.name for c in repo.recipients(require_chat_id=False)] == ["ali"]


def test_browser_refuses_to_send_before_login(tmp_path):
    browser = AccountBrowser(tmp_path / "account", login_timeout=1)
    transport = AccountTransport(browser)
    assert browser.is_logged_in is False
    with pytest.raises(AccountError):
        transport.send_text("09121234567", "سلام")
    with pytest.raises(AccountError):
        transport.get_me()
    status = browser.status()
    assert status["state"] == "idle"
    assert status["chats"] == []


def test_browser_close_without_jobs_is_safe(tmp_path):
    browser = AccountBrowser(tmp_path / "account")
    browser.close()  # no worker thread was started
    assert threading.active_count() >= 1
