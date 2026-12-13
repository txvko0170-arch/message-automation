"""Connection state and authentication for the active channel."""

from __future__ import annotations

from .logs import LogService
from .rubika import RubikaClient
from .security import SecretStore
from .transport import Transport, TransportError


class ConnectionManager:
    """Owns the token, the client and the current connection state.

    ``connect`` is blocking; the GUI calls it from a worker thread.
    """

    def __init__(
        self,
        secret_store: SecretStore,
        logger: LogService | None = None,
        client_factory=RubikaClient,
    ):
        self._secrets = secret_store
        self._log = logger
        self._client_factory = client_factory
        self._client: Transport | None = None
        self._token: str | None = None
        self._bot: dict = {}
        self._state = "disconnected"

    # ------------------------------------------------------------------ state
    @property
    def state(self) -> str:
        return self._state

    @property
    def is_connected(self) -> bool:
        return self._state == "connected" and self._client is not None

    @property
    def client(self) -> Transport | None:
        return self._client

    @property
    def token(self) -> str | None:
        return self._token

    @property
    def bot(self) -> dict:
        """Profile of the connected bot (``bot_title``, ``username``...)."""
        return dict(self._bot)

    @property
    def has_saved_token(self) -> bool:
        return self._secrets.has_secret()

    def mask(self) -> str:
        from .security import mask_token

        return mask_token(self._token)

    # -------------------------------------------------------------- connect
    def connect(self, token: str | None = None, remember: bool = True) -> dict:
        """Validate the token with ``getMe`` and keep the client.

        Raises :class:`TransportError` when the token or network fails.
        """
        candidate = (token or self._token or self._secrets.load() or "").strip()
        if not candidate:
            raise TransportError("توکن بات را وارد کنید.")

        self._state = "connecting"
        client = self._client_factory(candidate)
        try:
            bot = client.get_me()
        except TransportError:
            self._state = "error"
            client.close()
            if self._log:
                self._log.log("ERROR", "اتصال به روبیکا ناموفق بود", status="error")
            raise

        self._client = client
        self._token = candidate
        self._bot = bot
        self._state = "connected"
        if remember:
            try:
                self._secrets.save(candidate)
            except OSError:
                if self._log:
                    self._log.log("WARNING", "ذخیره امن توکن ممکن نشد")
        if self._log:
            self._log.log(
                "SUCCESS",
                f"به روبیکا متصل شد: {bot.get('bot_title') or bot.get('username') or 'بات'}",
                status="connected",
            )
        return bot

    def reconnect(self) -> dict:
        """Try the saved token again after a drop."""
        return self.connect(self._secrets.load(), remember=False)

    def disconnect(self, forget_token: bool = False) -> None:
        if self._client:
            self._client.close()
        self._client = None
        self._token = None
        self._bot = {}
        self._state = "disconnected"
        if forget_token:
            self._secrets.clear()
        if self._log:
            self._log.log("INFO", "اتصال قطع شد", status="disconnected")

    # ------------------------------------------------------------------ send
    def send_text(self, chat_id: str, text: str) -> str:
        if not self.is_connected or self._client is None:
            raise TransportError("بات متصل نیست. ابتدا در صفحه اتصال، اتصال را برقرار کنید.")
        return self._client.send_text(chat_id, text)
