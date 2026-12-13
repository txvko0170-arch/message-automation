"""Operation log: append-only JSONL file plus an in-memory ring buffer."""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

LEVELS = ("INFO", "SUCCESS", "WARNING", "ERROR")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class LogService:
    """Thread-safe logger used by the browser tools and the GUI."""

    def __init__(self, path: Path | None = None, max_memory: int = 2000):
        self.path = Path(path) if path else None
        self._lock = threading.RLock()
        self._entries: deque[dict[str, Any]] = deque(maxlen=max_memory)
        self._listeners: list[Callable[[dict[str, Any]], None]] = []

    def log(self, level: str, message: str, **details: Any) -> dict[str, Any]:
        """Record one event.  Extra fields go to ``details``."""
        entry: dict[str, Any] = {
            "timestamp": _now_iso(),
            "level": level if level in LEVELS else "INFO",
            "message": message,
        }
        if details:
            entry["details"] = details
        with self._lock:
            self._entries.append(entry)
            if self.path:
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    with self.path.open("a", encoding="utf-8") as handle:
                        handle.write(_json(entry) + "\n")
                except OSError:
                    pass  # logging must never crash the app
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(entry)
            except Exception:  # noqa: BLE001 - listener errors are not fatal
                continue
        return entry

    def entries(self, limit: int = 300) -> list[dict[str, Any]]:
        """Newest first."""
        with self._lock:
            return list(reversed(list(self._entries)))[:limit]

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            if self.path and self.path.exists():
                try:
                    self.path.unlink()
                except OSError:
                    pass


def _json(data: dict[str, Any]) -> str:
    import json

    return json.dumps(data, ensure_ascii=False)
