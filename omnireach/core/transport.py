"""Channel abstraction.

The GUI and the campaign engine talk to a :class:`Transport` only, so a
new channel (Telegram, WhatsApp) can be added later without touching the
UI or the engine.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


class TransportError(Exception):
    """Base error for any channel.  ``str(error)`` is user readable."""


@dataclass
class BotInfo:
    """Identity of the connected bot account."""

    bot_id: str = ""
    title: str = ""
    username: str = ""
    description: str = ""
    share_url: str = ""


class Transport(ABC):
    """Minimal interface every messaging channel implements."""

    name: str = "unknown"
    supports_phone_numbers: bool = False

    @abstractmethod
    def get_me(self) -> dict[str, Any]:
        """Return details of the authenticated bot.  Raises TransportError."""

    @abstractmethod
    def send_text(self, chat_id: str, text: str) -> str:
        """Send a text message and return the provider message id."""

    def close(self) -> None:
        """Release network resources.  Optional."""
