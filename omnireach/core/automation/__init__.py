"""Number list and categories, saved in one JSON file."""

from .store import (
    KINDS,
    AutomationStore,
    Category,
    CategoryMember,
    PhoneEntry,
    detect_kind,
)

__all__ = [
    "KINDS",
    "AutomationStore",
    "Category",
    "CategoryMember",
    "PhoneEntry",
    "detect_kind",
]
