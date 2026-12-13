"""Phone number normalization and validation (Iran mobile numbers).

The canonical format used everywhere in the app is the local Iranian
mobile format: ``09XXXXXXXXX`` (11 digits).  Inputs may use Persian or
Arabic digits, ``+98``, ``0098`` or ``98`` prefixes, spaces, dashes and
brackets.
"""

from __future__ import annotations

import re

_PERSIAN = "۰۱۲۳۴۵۶۷۸۹"
_ARABIC = "٠١٢٣٤٥٦٧٨٩"
_DIGIT_MAP = {ord(ch): str(i) for i, ch in enumerate(_PERSIAN)}
_DIGIT_MAP.update({ord(ch): str(i) for i, ch in enumerate(_ARABIC)})

# 09 + 9 digits; the third digit selects the operator block.
_MOBILE_RE = re.compile(r"^09\d{9}$")
_VALID_PREFIXES = ("090", "091", "092", "093", "099")

_SEPARATORS = re.compile(r"[\s\-()._/]+")


def normalize_digits(value: str) -> str:
    """Convert Persian/Arabic digits to ASCII and drop separators."""
    text = (value or "").translate(_DIGIT_MAP)
    return _SEPARATORS.sub("", text)


def normalize_phone(raw: str) -> str | None:
    """Return the canonical ``09XXXXXXXXX`` form, or ``None`` if invalid.

    >>> normalize_phone("+98 912 345 6789")
    '09123456789'
    >>> normalize_phone("۱۲۳")  # too short
    """
    text = normalize_digits(raw)
    if not text:
        return None

    if text.startswith("+"):
        text = text[1:]
    if text.startswith("00"):
        text = text[2:]

    # International form without the plus sign.
    if text.startswith("98") and len(text) == 12:
        text = "0" + text[2:]
    elif text.startswith("9") and len(text) == 10:
        text = "0" + text
    elif text.startswith("09") and len(text) == 11:
        pass

    if not _MOBILE_RE.match(text):
        return None
    if not text.startswith(_VALID_PREFIXES):
        return None
    return text


def is_valid_phone(raw: str) -> bool:
    """True when ``raw`` is an accepted Iranian mobile number."""
    return normalize_phone(raw) is not None


def mask_phone(phone: str) -> str:
    """Hide the middle digits of a number for display/logging."""
    if len(phone) < 7:
        return phone
    return f"{phone[:4]}***{phone[-4:]}"
