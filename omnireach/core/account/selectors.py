"""Page selectors for the Rubika web app.

The web app is not documented, so its markup can change at any time.  Every
selector is a *list* of candidates: the browser tries them in order and uses
the first one that exists on the page.  The lists live in
``<app data>/account/selectors.json`` so a user can fix them without a new
build of the app.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SITE_URL = "https://web.rubika.ir/"

# Order matters: the first candidate that exists wins.
DEFAULT_SELECTORS: dict[str, list[str]] = {
    "phone_input": [
        'input[type="tel"]',
        'input[placeholder*="شماره"]',
        'input[placeholder*="موبایل"]',
        'input[name*="phone"]',
        'input[name*="mobile"]',
        'input[autocomplete="tel"]',
        'input[inputmode="tel"]',
    ],
    "login_submit": [
        'button:has-text("ادامه")',
        'button:has-text("ورود")',
        'button:has-text("تایید")',
        'button:has-text("تأیید")',
        'button[type="submit"]',
    ],
    "code_input": [
        'input[placeholder*="کد"]',
        'input[autocomplete="one-time-code"]',
        'input[inputmode="numeric"]',
        'input[name*="code"]',
    ],
    "logged_in": [
        '[data-testid="chat-list"]',
        '[class*="chat-list"]',
        '[class*="chatList"]',
        '[class*="sidebar"] [class*="chat"]',
        'text=گفتگوها',
        'text=چت‌ها',
    ],
    "search_input": [
        'input[placeholder*="جست"]',
        'input[type="search"]',
        '[contenteditable="true"][data-placeholder*="جست"]',
        '[class*="search"] input',
        '[class*="Search"] input',
    ],
    "search_result": [
        '[class*="search"] [class*="result"]',
        '[class*="Search"] [class*="item"]',
        '[class*="search"] [class*="chat"]',
        '[class*="search"] li',
        '[role="listbox"] [role="option"]',
    ],
    "composer": [
        'div[contenteditable="true"][class*="input"]',
        'div[contenteditable="true"][class*="editor"]',
        '[class*="composer"] [contenteditable="true"]',
        'textarea[placeholder*="پیام"]',
        'textarea',
        'div[contenteditable="true"]',
    ],
    "chat_row": [
        '[class*="chat-list"] [class*="item"]',
        '[class*="chatList"] [class*="item"]',
        '[class*="chat"] [class*="row"]',
        '[role="listitem"]',
        '[class*="sidebar"] a',
    ],
}


@dataclass
class WebSelectors:
    """URL plus the selector candidates for each UI element."""

    url: str = SITE_URL
    groups: dict[str, list[str]] = field(
        default_factory=lambda: {key: list(value) for key, value in DEFAULT_SELECTORS.items()}
    )

    def get(self, name: str) -> list[str]:
        """Candidates for ``name``; falls back to the defaults."""
        values = self.groups.get(name)
        if values:
            return [str(item) for item in values if str(item).strip()]
        return list(DEFAULT_SELECTORS.get(name, []))

    def as_dict(self) -> dict[str, Any]:
        return {"url": self.url, "selectors": {k: list(v) for k, v in self.groups.items()}}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WebSelectors":
        selectors = cls(url=str(data.get("url") or SITE_URL))
        raw = data.get("selectors")
        if isinstance(raw, dict):
            for key, value in raw.items():
                if isinstance(value, list):
                    selectors.groups[str(key)] = [str(item) for item in value]
        return selectors

    @classmethod
    def load(cls, path: Path) -> "WebSelectors":
        """Read a saved file, or return the defaults when it is missing."""
        try:
            with Path(path).open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                return cls.from_dict(data)
        except (OSError, json.JSONDecodeError):
            pass
        return cls()

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.as_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
