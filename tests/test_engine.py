import threading

import pytest

from omnireach.core.engine import CampaignConfig, CampaignEngine, skip_reason
from omnireach.core.logs import LogService
from omnireach.core.models import Consent, Contact, SendStatus
from omnireach.core.transport import Transport, TransportError


class FakeTransport(Transport):
    name = "fake"

    def __init__(self, fail_for=()):
        self.sent = []
        self.fail_for = set(fail_for)

    def get_me(self):
        return {"bot_title": "Test"}

    def send_text(self, chat_id, text):
        if chat_id in self.fail_for:
            raise TransportError("روبیکا خطا برگرداند (INVALID_CHAT)")
        self.sent.append((chat_id, text))
        return f"m-{len(self.sent)}"


class RecordingSleeper:
    def __init__(self):
        self.calls = []

    def __call__(self, seconds):
        self.calls.append(seconds)


def contact(phone, chat_id="c1", consent=Consent.GRANTED, name="n"):
    return Contact(phone=phone, chat_id=chat_id, consent=consent, name=name)


def test_sends_to_eligible_contacts_with_delay(tmp_path):
    transport = FakeTransport()
    sleeper = RecordingSleeper()
    log = LogService(tmp_path / "logs.jsonl")
    engine = CampaignEngine(transport, log, sleeper=sleeper, jitter=lambda a, b: b)

    contacts = [contact("09121234567", "c1"), contact("09127654321", "c2")]
    run = engine.run(contacts, CampaignConfig("سلام", 10, 20))

    assert run.stats.sent == 2 and run.stats.failed == 0
    assert transport.sent == [("c1", "سلام"), ("c2", "سلام")]
    # Delay only between messages, equal to the max of the window.
    assert len(sleeper.calls) > 0
    assert sum(sleeper.calls) == pytest.approx(20, abs=0.05)

    # One log line per attempt, containing phone, time and status.
    entries = [e for e in log.entries() if e.get("status") in ("sent", "failed", "skipped")]
    assert len(entries) == 2
    assert entries[0]["status"] == "sent"
    assert entries[0]["timestamp"]


def test_skips_contacts_without_consent_or_chat(tmp_path):
    transport = FakeTransport()
    engine = CampaignEngine(transport, sleeper=RecordingSleeper(), jitter=lambda a, b: 0)

    contacts = [
        contact("09121234567", consent=Consent.REVOKED),
        contact("09127654321", consent=Consent.UNKNOWN),
        contact("09351112233", chat_id="", consent=Consent.GRANTED),
    ]
    run = engine.run(contacts, CampaignConfig("متن", 1, 1))

    assert run.stats.skipped == 3
    assert transport.sent == []
    reasons = " ".join(r.error for r in run.records)
    assert "انصراف" in reasons
    assert "chat_id" in reasons or "شناسه چت" in reasons
    assert run.records[0].status is SendStatus.SKIPPED


def test_failure_is_recorded_and_does_not_stop_the_run(tmp_path):
    transport = FakeTransport(fail_for={"bad"})
    engine = CampaignEngine(transport, sleeper=RecordingSleeper(), jitter=lambda a, b: 0)

    contacts = [contact("09121234567", "bad"), contact("09127654321", "ok")]
    run = engine.run(contacts, CampaignConfig("متن", 1, 1))

    assert run.stats.failed == 1 and run.stats.sent == 1
    failed = [r for r in run.records if r.status is SendStatus.FAILED][0]
    assert "INVALID_CHAT" in failed.error
    assert failed.phone == "09121234567"


def test_stop_event_aborts_campaign():
    transport = FakeTransport()
    engine = CampaignEngine(transport, sleeper=lambda s: None, jitter=lambda a, b: 0)
    stop = threading.Event()
    seen = []

    def on_result(record):
        seen.append(record)
        stop.set()  # stop after the first result

    contacts = [contact(f"0912123456{i}", f"c{i}") for i in range(5)]
    run = engine.run(contacts, CampaignConfig("x", 1, 1), stop_event=stop, on_result=on_result)

    assert run.stats.aborted is True
    assert len(seen) == 1
    assert run.stats.sent == 1


def test_waits_are_interruptible_while_delaying():
    transport = FakeTransport()
    engine = CampaignEngine(transport, sleeper=lambda s: None, jitter=lambda a, b: 200)
    stop = threading.Event()

    def on_result(_record):
        stop.set()

    contacts = [contact("09121234567", "c1"), contact("09127654321", "c2")]
    run = engine.run(contacts, CampaignConfig("x", 200, 200), stop_event=stop, on_result=on_result)
    assert run.stats.aborted is True and run.stats.sent == 1


def test_validation_rejects_bad_config():
    engine = CampaignEngine(FakeTransport())
    try:
        engine.run([], CampaignConfig("   ", 10, 20))
        raise AssertionError("expected ValueError")
    except ValueError:
        pass

    try:
        engine.run([], CampaignConfig("متن", 20, 10))
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_progress_callback_reports_counts():
    transport = FakeTransport()
    engine = CampaignEngine(transport, sleeper=lambda s: None, jitter=lambda a, b: 0)
    progress = []
    contacts = [contact("09121234567", "c1"), contact("09127654321", "c2")]
    engine.run(contacts, CampaignConfig("x", 1, 1), on_progress=lambda d, t: progress.append((d, t)))
    assert progress == [(1, 2), (2, 2)]


def test_skip_reason_covers_all_blockers():
    assert "انصراف" in skip_reason(contact("09121234567", consent=Consent.REVOKED))
    assert "رضایت" in skip_reason(contact("09121234567", consent=Consent.UNKNOWN))
    assert "شناسه چت" in skip_reason(contact("09121234567", chat_id=""))
    assert skip_reason(contact("09121234567", "c1")) is None
