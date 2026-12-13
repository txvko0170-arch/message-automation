"""Rubika Bot API client (official API: https://rubika.ir/botapi).

Key limitation of the official API, by design:

* A bot can only send to a ``chat_id``.  There is **no** endpoint that
  resolves a phone number to a chat id, and no endpoint that sends to a
  phone number.  The person must open the bot in Rubika and press
  "start" (or send a message) first.  The app then learns the chat id
  from ``getUpdates``; the user can also enter a known chat id by hand.
* This module never uses unofficial/user-account APIs.
"""

from __future__ import annotations

from typing import Any

import requests

from .transport import BotInfo, Transport, TransportError

DEFAULT_BASE_URL = "https://botapi.rubika.ir/v3"
DEFAULT_TIMEOUT = 20


class RubikaError(TransportError):
    """API or network error, with a message that is safe to show."""


class RubikaClient(Transport):
    """Thin wrapper around ``https://botapi.rubika.ir/v3/{token}/{method}``."""

    name = "rubika"
    supports_phone_numbers = False

    def __init__(
        self,
        token: str,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
        session: requests.Session | None = None,
    ):
        if not token or not token.strip():
            raise RubikaError("توکن بات خالی است.")
        self._token = token.strip()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._session = session or requests.Session()

    # ---------------------------------------------------------------- helpers
    @property
    def masked_token(self) -> str:
        return f"{self._token[:4]}…{self._token[-4:]}"

    def _url(self, method: str) -> str:
        return f"{self._base_url}/{self._token}/{method.lstrip('/')}"

    def _call(self, method: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        """POST one method and return the ``data`` part of the answer."""
        try:
            response = self._session.post(
                self._url(method), json=payload or {}, timeout=self._timeout
            )
        except requests.Timeout as exc:
            raise RubikaError("پاسخی از سرور روبیکا دریافت نشد (Timeout).") from exc
        except requests.RequestException as exc:
            raise RubikaError(
                "ارتباط با سرور روبیکا برقرار نشد. اتصال اینترنت را بررسی کنید."
            ) from exc

        if response.status_code >= 500:
            raise RubikaError("سرور روبیکا موقتاً در دسترس نیست. کمی بعد دوباره تلاش کنید.")

        try:
            body = response.json()
        except ValueError as exc:
            raise RubikaError("پاسخ سرور روبیکا قابل خواندن نیست.") from exc

        if not isinstance(body, dict):
            raise RubikaError("ساختار پاسخ سرور روبیکا ناشناخته است.")

        status = str(body.get("status", "OK")).upper()
        if status != "OK":
            detail = body.get("message") or body.get("description") or body.get("error") or ""
            message = f"روبیکا خطا برگرداند ({status})"
            if detail:
                message = f"{message}: {detail}"
            raise RubikaError(message)

        data = body.get("data")
        if isinstance(data, dict):
            return data
        return {k: v for k, v in body.items() if k != "status"}

    # ------------------------------------------------------------------- api
    def get_me(self) -> dict[str, Any]:
        """Verify the token and return the bot profile."""
        data = self._call("getMe")
        bot = data.get("bot", data)
        if not isinstance(bot, dict) or not bot:
            raise RubikaError("اطلاعات بات دریافت نشد. توکن را بررسی کنید.")
        return bot

    def bot_info(self) -> BotInfo:
        bot = self.get_me()
        return BotInfo(
            bot_id=str(bot.get("bot_id", "")),
            title=str(bot.get("bot_title", "")),
            username=str(bot.get("username", "")),
            description=str(bot.get("description", "")),
            share_url=str(bot.get("share_url", "")),
        )

    def send_text(self, chat_id: str, text: str) -> str:
        """Send one text message.  Returns the message id."""
        chat_id = (chat_id or "").strip()
        if not chat_id:
            raise RubikaError("شناسه چت (chat_id) خالی است.")
        if not (text or "").strip():
            raise RubikaError("متن پیام خالی است.")
        data = self._call("sendMessage", {"chat_id": chat_id, "text": text})
        message_id = str(data.get("message_id", ""))
        if not message_id:
            raise RubikaError("روبیکا پیام را تأیید نکرد (message_id دریافت نشد).")
        return message_id

    def get_updates(self, offset_id: str | None = None, limit: int = 50) -> tuple[list[dict], str]:
        """Long-polling variant: return ``(updates, next_offset_id)``."""
        payload: dict[str, Any] = {"limit": limit}
        if offset_id:
            payload["offset_id"] = offset_id
        data = self._call("getUpdates", payload)
        updates = data.get("updates") or []
        return list(updates), str(data.get("next_offset_id", ""))

    def close(self) -> None:
        self._session.close()
