"""Slow, visible delivery: one message, then a delay, then the next one.

The runner lives on the GUI thread and uses single-shot timers, so the
browser stays responsive and the user can watch every step.  ``stop()``
takes effect after the current message.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

from .rubika_browser import RubikaBrowser

MIN_DELAY = 5


class BroadcastRunner(QObject):
    """Sends one text to a list of targets, with a fixed delay."""

    progress = Signal(int, int)  # done, total
    item_done = Signal(str, bool, str)  # target, ok, detail
    finished = Signal(bool)  # True when the list was completed

    def __init__(self, browser: RubikaBrowser, parent: QObject | None = None):
        super().__init__(parent)
        self._browser = browser
        self._targets: list[str] = []
        self._text = ""
        self._delay = 60.0
        self._index = 0
        self._running = False
        self._stopped = False

    # ------------------------------------------------------------------ state
    def is_running(self) -> bool:
        return self._running

    @property
    def total(self) -> int:
        return len(self._targets)

    @property
    def done(self) -> int:
        return self._index

    # ---------------------------------------------------------------- control
    def start(self, targets: list[str], text: str, delay_seconds: float) -> None:
        """Start a fresh run.  Raises ``ValueError`` on bad input."""
        if self._running:
            raise ValueError("یک ارسال در حال انجام است.")
        if not text.strip():
            raise ValueError("متن پیام خالی است.")
        if not targets:
            raise ValueError("این دسته هیچ مخاطبی ندارد.")
        if not self._browser.available:
            raise ValueError("مرورگر داخلی در دسترس نیست.")

        self._targets = list(targets)
        self._text = text
        self._delay = max(MIN_DELAY, float(delay_seconds))
        self._index = 0
        self._stopped = False
        self._running = True
        self.progress.emit(0, self.total)
        QTimer.singleShot(0, self._send_next)

    def stop(self) -> None:
        """Stop after the current message."""
        if self._running:
            self._stopped = True

    # ------------------------------------------------------------------- loop
    def _send_next(self) -> None:
        if not self._running:
            return
        if self._stopped or self._index >= self.total:
            self._finish(completed=not self._stopped)
            return
        target = self._targets[self._index]
        self._browser.send_message(target, self._text, self._on_result)

    def _on_result(self, ok: bool, detail: str) -> None:
        if not self._running:
            return
        target = self._targets[self._index] if self._index < self.total else ""
        self._index += 1
        self.item_done.emit(target, ok, detail)
        self.progress.emit(self._index, self.total)
        if self._stopped or self._index >= self.total:
            self._finish(completed=not self._stopped)
            return
        QTimer.singleShot(int(self._delay * 1000), self._send_next)

    def _finish(self, completed: bool) -> None:
        if not self._running:
            return
        self._running = False
        self.finished.emit(completed)
