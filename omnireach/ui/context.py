"""Application services shared by all pages."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ..core.connection import ConnectionManager
from ..core.contacts import ContactRepository
from ..core.logs import LogService
from ..core.security import SecretStore
from ..core.storage import AppSettings, SettingsStore, TemplateStore, default_data_dir


class AppContext(QObject):
    """Holds the services and broadcasts change events to the pages."""

    connection_changed = Signal()
    contacts_changed = Signal()
    campaign_finished = Signal(object)

    def __init__(self, data_dir: Path | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self.data_dir = Path(data_dir) if data_dir else default_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.log = LogService(self.data_dir / "logs.jsonl")
        self.settings_store = SettingsStore(self.data_dir / "settings.json")
        self.settings: AppSettings = self.settings_store.load()
        self.templates = TemplateStore(self.data_dir / "templates.json")
        self.contacts = ContactRepository(self.data_dir / "contacts.json")
        self.secrets = SecretStore(self.data_dir / "token.enc", self.data_dir / "secret.key")
        self.connection = ConnectionManager(self.secrets, self.log)
        self.last_run = None

    def save_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        self.settings_store.save(settings)
