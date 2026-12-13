"""Small JSON persistence layer.

All app data lives in a single directory (see ``default_data_dir``):

* ``settings.json``   delays and UI preferences
* ``contacts.json``   contacts, consent and chat ids
* ``templates.json``  saved message texts
* ``logs.jsonl``      append-only operation log
* ``token.enc``       encrypted Rubika bot token
* ``secret.key``      local encryption key (file mode 0600)
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable


def default_data_dir() -> Path:
    """Per-user writable directory for app data."""
    override = os.environ.get("OMNIREACH_DATA_DIR")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("APPDATA")
    path = Path(base) / "OmniReach" if base else Path.home() / ".omnireach"
    return path


class JsonStore:
    """Thread-safe JSON document with atomic writes."""

    def __init__(self, path: Path, default_factory: Callable[[], Any]):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._default_factory = default_factory
        self._data = self._load()

    def _load(self) -> Any:
        if not self.path.exists():
            return self._default_factory()
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        except (json.JSONDecodeError, OSError):
            # A broken file must not stop the app; keep a backup copy.
            try:
                self.path.replace(self.path.with_suffix(self.path.suffix + ".broken"))
            except OSError:
                pass
            return self._default_factory()

    @property
    def data(self) -> Any:
        with self._lock:
            return self._data

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(self._data, handle, ensure_ascii=False, indent=2)
                os.replace(tmp_name, self.path)
            except OSError:
                Path(tmp_name).unlink(missing_ok=True)
                raise


@dataclass
class AppSettings:
    """Persisted settings.  Delays are in seconds."""

    min_delay: float = 10.0
    max_delay: float = 20.0

    def validate(self) -> str | None:
        """Return an error message, or ``None`` when the values are usable."""
        if self.min_delay < 0 or self.max_delay < 0:
            return "فاصله زمانی نمی‌تواند منفی باشد."
        if self.max_delay < self.min_delay:
            return "حداکثر فاصله زمانی باید بزرگ‌تر یا مساوی حداقل باشد."
        if self.min_delay < 1:
            return "حداقل فاصله زمانی نباید کمتر از ۱ ثانیه باشد."
        return None


class SettingsStore:
    """Loads and saves :class:`AppSettings`."""

    def __init__(self, path: Path):
        self._store = JsonStore(path, lambda: asdict(AppSettings()))

    def load(self) -> AppSettings:
        data = self._store.data
        return AppSettings(
            min_delay=float(data.get("min_delay", 10.0)),
            max_delay=float(data.get("max_delay", 20.0)),
        )

    def save(self, settings: AppSettings) -> None:
        self._store._data = asdict(settings)  # noqa: SLF001 - same package
        self._store.save()


class TemplateStore:
    """Saved message texts, newest first."""

    def __init__(self, path: Path):
        self._store = JsonStore(path, lambda: {"version": 1, "templates": []})

    def all(self) -> list[dict[str, str]]:
        return list(self._store.data.get("templates", []))

    def add(self, title: str, body: str) -> None:
        templates = [t for t in self.all() if t.get("body") != body]
        templates.insert(0, {"title": title.strip() or body[:32], "body": body})
        self._store.data["templates"] = templates[:50]
        self._store.save()

    def delete(self, index: int) -> None:
        templates = self.all()
        if 0 <= index < len(templates):
            del templates[index]
            self._store.data["templates"] = templates
            self._store.save()
