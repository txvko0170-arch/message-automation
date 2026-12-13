"""Render the pages to PNG for the docs (offscreen, no display needed).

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


def seed(ctx) -> None:
    store = ctx.store
    if store.phones():
        return
    ctx.save_account("09121234567", "پشتیبانی فروش")
    store.add_phone("سارا محمدی", "09121234567")
    store.add_phone("رضا کریمی", "09127654321")
    store.add_phone("مریم رضایی", "09351112233")
    store.add_phone("علی احمدی", "09901234567")
    entries = store.phones()
    store.mark_registered(entries[0].id)

    customers = store.add_category("مشتریان شهر تهران")
    store.add_member(customers.id, "09121234567", "سارا")
    store.add_member(customers.id, "09127654321", "رضا")
    store.add_member(customers.id, "c0A1B2C3D4", "گروه فروش")
    store.add_member(customers.id, "مریم رضایی")
    store.add_category("همکاران")


def main() -> int:
    if DATA_DIR.exists():
        shutil.rmtree(DATA_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    from omnireach.app import create_app

    app, window = create_app([])
    seed(window.ctx)
    window.resize(1400, 880)
    window.show()
    app.processEvents()

    page = window.rubika_page
    page.account_status.setText("ذخیره شد.")
    page.login_badge.setText("وارد شده")
    page.login_badge.set_tone("success")
    page.page_label.setText("صفحه: روبیکا")
    page.channels_label.setText("گفتگوها: ۱۲")

    shots = [
        ("01-rubika", lambda: page.open_browser()),
        ("02-lists", lambda: (page.open_automation(), page.automation.tabs.setCurrentIndex(0))),
        ("03-categories", lambda: page.automation.tabs.setCurrentIndex(1)),
        ("04-send", lambda: page.automation.tabs.setCurrentIndex(2)),
    ]
    for name, prepare in shots:
        prepare()
        for _ in range(4):
            app.processEvents()
        window.layout().activate()
        app.processEvents()
        target = OUT_DIR / f"{name}.png"
        window.grab().save(str(target))
        print("saved", target)

    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
