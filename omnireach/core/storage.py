"""Small JSON persistence layer.

All app data lives in one writable directory (see :func:`default_data_dir`):

* ``automation.json``  the number list and the categories
* ``account.json``     the phone number the user works with
* ``logs.jsonl``       append-only operation log
* ``web/``             the browser profile of the embedded Rubika page
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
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
