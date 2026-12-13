"""Operation log: append-only JSONL file plus an in-memory ring buffer."""

from __future__ import annotations

import csv
import json
import threading
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .models import SendRecord

LEVELS = ("INFO", "SUCCESS", "WARNING", "ERROR")

LEVEL_LABELS = {
    "INFO": "اطلاع",
    "SUCCESS": "موفق",
    "WARNING": "هشدار",
    "ERROR": "خطا",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class LogService:
    """Thread-safe logger used by the engine, the connection and the GUI."""

    def __init__(self, path: Path | None = None, max_memory: int = 3000):
        self.path = Path(path) if path else None
        self._lock = threading.RLock()
        self._entries: deque[dict[str, Any]] = deque(maxlen=max_memory)
        self._listeners: list[Callable[[dict[str, Any]], None]] = []
        if self.path and self.path.exists():
            self._load_recent()

    def _load_recent(self) -> None:
        """Read the tail of the log file so the UI has history at start."""
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()[-500:]
        except OSError:
            return
        for line in lines:
            try:
                self._entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    # --------------------------------------------------------------- writing
    def log(
        self,
        level: str,
        message: str,
        *,
        phone: str = "",
        status: str = "",
        error: str = "",
        **details: Any,
    ) -> dict[str, Any]:
        """Record one event.  Unknown fields go to ``details``."""
        entry: dict[str, Any] = {
            "timestamp": _now_iso(),
            "level": level if level in LEVELS else "INFO",
            "message": message,
            "phone": phone,
            "status": status,
            "error": error,
        }
        if details:
            entry["details"] = details
        with self._lock:
            self._entries.append(entry)
            if self.path:
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    with self.path.open("a", encoding="utf-8") as handle:
                        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
                except OSError:
                    pass  # logging must never crash the app
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(entry)
            except Exception:  # noqa: BLE001 - listener errors are not fatal
                continue
        return entry

    def log_result(self, record: SendRecord) -> dict[str, Any]:
        """Log one delivery attempt (requirement 6: number, time, status, reason)."""
        from .phone import mask_phone

        if record.status.value == "sent":
            return self.log(
                "SUCCESS",
                "پیام با موفقیت ارسال شد",
                phone=mask_phone(record.phone),
                status=record.status.value,
                message_id=record.message_id,
            )
        if record.status.value == "skipped":
            return self.log(
                "WARNING",
                "ارسال انجام نشد و رد شد",
                phone=mask_phone(record.phone),
                status=record.status.value,
                error=record.error,
            )
        return self.log(
            "ERROR",
            "ارسال پیام ناموفق بود",
            phone=mask_phone(record.phone),
            status=record.status.value,
            error=record.error,
        )

    # --------------------------------------------------------------- reading
    def entries(self, limit: int = 500, level: str | None = None) -> list[dict[str, Any]]:
        """Newest first."""
        with self._lock:
            items = list(self._entries)
        if level and level in LEVELS:
            items = [e for e in items if e.get("level") == level]
        return list(reversed(items))[:limit]

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            if self.path and self.path.exists():
                try:
                    self.path.unlink()
                except OSError:
                    pass

    def export_csv(self, target: Path) -> int:
        """Write all in-memory entries to a CSV file.  Returns row count."""
        rows = self.entries(limit=1_000_000)
        with Path(target).open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["زمان", "سطح", "پیام", "شماره", "وضعیت", "خطا"])
            for entry in rows:
                writer.writerow([
                    entry.get("timestamp", ""),
                    LEVEL_LABELS.get(entry.get("level", ""), entry.get("level", "")),
                    entry.get("message", ""),
                    entry.get("phone", ""),
                    entry.get("status", ""),
                    entry.get("error", ""),
                ])
        return len(rows)

    # ------------------------------------------------------------- listeners
    def add_listener(self, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)
