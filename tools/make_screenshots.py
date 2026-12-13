"""Render every page to PNG for the docs (offscreen, no display needed).

Usage:  QT_QPA_PLATFORM=offscreen .venv/bin/python tools/make_screenshots.py
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DATA_DIR = Path("/tmp/omni_screenshots")
OUT_DIR = ROOT / "docs" / "screenshots"
os.environ["OMNIREACH_DATA_DIR"] = str(DATA_DIR)

from omnireach.core.models import Consent  # noqa: E402
from omnireach.core.transport import Transport  # noqa: E402
from omnireach.ui.context import AppContext  # noqa: E402


class DemoTransport(Transport):
    """Fake channel used only to render a connected state."""

    name = "rubika"

    def get_me(self):
        return {}

    def send_text(self, chat_id, text):
        return "demo"


BOT_PROFILE = {
    "bot_id": "b0A1B2C3D4E5F6",
    "bot_title": "OmniReach Demo",
    "username": "omnireach_demo_bot",
    "description": "حساب نمایشی برای تصاویر مستندات",
    "share_url": "https://rubika.ir/omnireach_demo_bot",
}

DEMO_CONTACTS = [
    ("09121234567", "سارا محمدی", "c0A1B2C3", Consent.GRANTED),
    ("09127654321", "رضا کریمی", "c0D4E5F6", Consent.GRANTED),
    ("09351112233", "مریم رضایی", "c0G7H8I9", Consent.GRANTED),
    ("09901234567", "علی احمدی", "", Consent.GRANTED),
    ("09011223344", "نگار سلطانی", "c0J1K2L3", Consent.REVOKED),
    ("09125556677", "حسین نادری", "c0M4N5O6", Consent.UNKNOWN),
]


def seed(ctx: AppContext) -> None:
    if ctx.contacts.count() == 0:
        for phone, name, chat_id, consent in DEMO_CONTACTS:
            ctx.contacts.add(phone, name=name, chat_id=chat_id, consent=consent)
        ctx.log.log("SUCCESS", "پیام با موفقیت ارسال شد", phone="0912***4567", status="sent")
        ctx.log.log("ERROR", "ارسال پیام ناموفق بود", phone="0990***4567",
                    status="failed", error="شناسه چت ثبت نشده است؛ مخاطب باید ابتدا بات را در روبیکا استارت کند.")
        ctx.log.log("SUCCESS", "پیام با موفقیت ارسال شد", phone="0912***4321", status="sent")
        ctx.log.log("WARNING", "ارسال انجام نشد و رد شد", phone="0901***3344",
                    status="skipped", error="مخاطب از دریافت پیام انصراف داده است.")

    # Present a connected account for the screenshots.
    ctx.connection._client = DemoTransport()  # noqa: SLF001
    ctx.connection._bot = dict(BOT_PROFILE)  # noqa: SLF001
    ctx.connection._token = "demo-token-1234567890"  # noqa: SLF001
    ctx.connection._state = "connected"  # noqa: SLF001

    # Show the personal account in the logged-in state for the screenshots.
    ctx.account._logged_in = True  # noqa: SLF001 - demo state only
    ctx.account._set_status(  # noqa: SLF001
        "logged_in",
        "ورود به حساب انجام شد.",
        account={"title": "روبیکا — حساب کاری", "url": "https://web.rubika.ir/"},
        chats=[
            {"name": "سارا محمدی", "preview": "سلام، قیمت محصول چنده؟"},
            {"name": "رضا کریمی", "preview": "ممنون از راهنمایی‌تون"},
            {"name": "مریم رضایی", "preview": "سفارش من کی می‌رسه؟"},
        ],
    )

    if not ctx.templates.all():
        ctx.templates.add("یادآوری جلسه", "سلام {name} عزیز،\nجلسه فردا ساعت ۱۰ برگزار می‌شود.")


def main() -> int:
    if DATA_DIR.exists():
        shutil.rmtree(DATA_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    from omnireach.app import create_app

    app, window = create_app([])
    seed(window.ctx)
    window.resize(1360, 860)
    window.show()
    window._on_connection_changed()  # noqa: SLF001 - refresh the sidebar chip
    app.processEvents()

    pages = [
        ("dashboard", "01-dashboard"),
        ("connection", "02-connection"),
        ("account", "07-account"),
        ("contacts", "03-contacts"),
        ("messaging", "04-messaging"),
        ("campaign", "05-campaign"),
        ("logs", "06-logs"),
    ]
    for key, filename in pages:
        window.navigate(key)
        page = window.pages[key]
        refresh = getattr(page, "refresh", None)
        if callable(refresh):
            refresh()
        for _ in range(3):
            app.processEvents()
        window.layout().activate()
        app.processEvents()
        target = OUT_DIR / f"{filename}.png"
        window.grab().save(str(target))
        print("saved", target)

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
