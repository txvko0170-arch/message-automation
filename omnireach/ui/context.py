"""Application services shared by the pages."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject

from ..core.automation import AutomationStore
from ..core.logs import LogService
from ..core.storage import JsonStore, default_data_dir
from ..core.workflow import WorkflowStore


class AppContext(QObject):
    """Owns the data directory and the saved data."""

    def __init__(self, data_dir: Path | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self.data_dir = Path(data_dir) if data_dir else default_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.log = LogService(self.data_dir / "logs.jsonl")
        self.store = AutomationStore(self.data_dir / "automation.json")
        self.workflow = WorkflowStore(self.data_dir / "workflow.json")
        self.account_store = JsonStore(
            self.data_dir / "account.json", lambda: {"phone": "", "title": ""}
        )

    # ---------------------------------------------------------------- account
    @property
    def account_phone(self) -> str:
        return str(self.account_store.data.get("phone") or "")

    @property
    def account_title(self) -> str:
        return str(self.account_store.data.get("title") or "")

    def save_account(self, phone: str, title: str) -> None:
        self.account_store.data["phone"] = phone
        self.account_store.data["title"] = title
        self.account_store.save()
