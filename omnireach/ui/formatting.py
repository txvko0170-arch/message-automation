"""Display helpers shared by the pages."""

from __future__ import annotations

from datetime import datetime

from .theme import TONE_COLORS  # noqa: F401  (re-exported for convenience)

STATUS_TEXT = {
    "sent": "ارسال شد",
    "failed": "ناموفق",
    "skipped": "رد شد",
    "connected": "متصل",
    "disconnected": "قطع",
    "error": "خطا",
}

LEVEL_TEXT = {
    "INFO": "اطلاع",
    "SUCCESS": "موفق",
    "WARNING": "هشدار",
    "ERROR": "خطا",
}

LEVEL_TONE = {
    "INFO": "info",
    "SUCCESS": "success",
    "WARNING": "warning",
    "ERROR": "danger",
}

STATUS_TONE = {"sent": "success", "failed": "danger", "skipped": "warning"}


def format_time(value: str | None) -> str:
    """Convert an ISO timestamp to local ``YYYY-MM-DD HH:MM``."""
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return str(value)
    return parsed.astimezone().strftime("%Y-%m-%d %H:%M")


def format_clock(value: str | None) -> str:
    """Local ``HH:MM:SS`` for the activity feed."""
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return str(value)
    return parsed.astimezone().strftime("%H:%M:%S")
