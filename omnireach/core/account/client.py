"""Transport that sends messages through the logged-in web session."""

from __future__ import annotations

from typing import Any

from ..transport import Transport
from .browser import AccountBrowser, AccountError


class AccountTransport(Transport):
    """Sends from the user's own account, like a person using the web app.

    ``supports_phone_numbers`` is true: the browser searches the account's
    own contact list by phone number, so a ``chat_id`` is not needed.
    """

    name = "rubika-account"
    supports_phone_numbers = True

    def __init__(self, browser: AccountBrowser):
        self._browser = browser

    @property
    def browser(self) -> AccountBrowser:
        return self._browser

    def get_me(self) -> dict[str, Any]:
        if not self._browser.is_logged_in:
            raise AccountError("حساب شخصی وارد نشده است. ابتدا در صفحه «حساب شخصی» وارد شوید.")
        return dict(self._browser.status().get("account") or {})

    def send_text(self, target: str, text: str) -> str:
        if not self._browser.is_logged_in:
            raise AccountError("حساب شخصی وارد نشده است. ابتدا در صفحه «حساب شخصی» وارد شوید.")
        return self._browser.send(target, text)

    def close(self) -> None:
        """The browser stays open: the user may want to keep reading chats."""
