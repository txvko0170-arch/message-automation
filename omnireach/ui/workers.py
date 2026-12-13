"""QThread workers: network calls never run on the GUI thread."""

from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal

from ..core.engine import CampaignConfig, CampaignEngine
from ..core.models import SendStatus
from ..core.transport import TransportError
from .context import AppContext


class ConnectWorker(QThread):
    """Verifies a token with ``getMe`` off the GUI thread."""

    succeeded = Signal(dict)
    failed = Signal(str)

    def __init__(self, ctx: AppContext, token: str | None = None, remember: bool = True):
        super().__init__()
        self._ctx = ctx
        self._token = token
        self._remember = remember

    def run(self) -> None:  # noqa: D401 - QThread entry point
        try:
            bot = self._ctx.connection.connect(self._token, remember=self._remember)
            self.succeeded.emit(bot)
        except TransportError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # noqa: BLE001 - a worker must never crash the app
            self.failed.emit(f"خطای پیش‌بینی‌نشده: {exc}")


class BrowserSetupWorker(QThread):
    """Downloads Chromium for the personal-account channel."""

    progress = Signal(str)
    succeeded = Signal(str)
    failed = Signal(str)

    def run(self) -> None:  # noqa: D401 - QThread entry point
        from ..core.account import install_chromium

        try:
            output = install_chromium(progress=lambda message: self.progress.emit(message))
            self.succeeded.emit(output)
        except Exception as exc:  # noqa: BLE001 - a worker must never crash the app
            self.failed.emit(str(exc))


class AccountActionWorker(QThread):
    """Runs one blocking browser action (send, snapshot) off the GUI thread."""

    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, action):
        super().__init__()
        self._action = action

    def run(self) -> None:  # noqa: D401 - QThread entry point
        try:
            self.succeeded.emit(self._action())
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class CampaignWorker(QThread):
    """Runs the campaign engine and reports progress to the GUI."""

    progress = Signal(int, int)
    result = Signal(object)
    finished_run = Signal(object)
    failed = Signal(str)

    def __init__(self, ctx: AppContext, config: CampaignConfig):
        super().__init__()
        self._ctx = ctx
        self._config = config
        self._stop = threading.Event()

    def stop(self) -> None:
        """Ask the engine to stop after the current message."""
        self._stop.set()

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    def run(self) -> None:
        transport = self._ctx.active_transport()
        if transport is None:
            self.failed.emit(
                "هیچ کانالی متصل نیست. در صفحه «حساب شخصی» وارد شوید یا در صفحه «اتصال» بات را وصل کنید."
            )
            return

        engine = CampaignEngine(transport, self._ctx.log)

        def handle_result(record) -> None:
            if record.status is SendStatus.SENT:
                try:
                    self._ctx.contacts.mark_sent(record.contact_id)
                except Exception:  # noqa: BLE001 - bookkeeping must not stop the run
                    pass
            self.result.emit(record)

        try:
            run = engine.run(
                self._ctx.contacts.all(),
                self._config,
                stop_event=self._stop,
                on_result=handle_result,
                on_progress=lambda done, total: self.progress.emit(done, total),
            )
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"اجرای کمپین متوقف شد: {exc}")
            return
        self._ctx.last_run = run
        self.finished_run.emit(run)
