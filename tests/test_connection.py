from omnireach.core.connection import ConnectionManager
from omnireach.core.logs import LogService
from omnireach.core.security import SecretStore
from omnireach.core.transport import TransportError


class FakeClient:
    """Minimal stand-in for :class:`RubikaClient`."""

    instances = []

    def __init__(self, token):
        self.token = token
        self.closed = False
        FakeClient.instances.append(self)

    def get_me(self):
        if self.token == "bad":
            raise TransportError("توکن نامعتبر است")
        return {"bot_title": "Test Bot", "username": "test_bot", "bot_id": "1"}

    def send_text(self, chat_id, text):
        return f"m-{chat_id}"

    def close(self):
        self.closed = True


def make_manager(tmp_path):
    secrets = SecretStore(tmp_path / "token.enc", tmp_path / "secret.key")
    log = LogService(tmp_path / "logs.jsonl")
    return ConnectionManager(secrets, log, client_factory=FakeClient), secrets, log


def test_connect_verifies_and_saves_encrypted_token(tmp_path):
    manager, secrets, log = make_manager(tmp_path)
    bot = manager.connect("good-token")

    assert bot["bot_title"] == "Test Bot"
    assert manager.is_connected
    assert secrets.load() == "good-token"
    # The token must never appear in the log file.
    assert "good-token" not in (tmp_path / "logs.jsonl").read_text(encoding="utf-8")


def test_failed_connect_keeps_state_and_stores_nothing(tmp_path):
    manager, secrets, _log = make_manager(tmp_path)
    try:
        manager.connect("bad")
        raise AssertionError("expected TransportError")
    except TransportError as exc:
        assert "نامعتبر" in str(exc)
    assert not manager.is_connected
    assert manager.state == "error"
    assert secrets.load() is None


def test_send_requires_a_connection(tmp_path):
    manager, _secrets, _log = make_manager(tmp_path)
    try:
        manager.send_text("chat", "hi")
        raise AssertionError("expected TransportError")
    except TransportError as exc:
        assert "متصل نیست" in str(exc)


def test_reconnect_uses_saved_token(tmp_path):
    manager, _secrets, _log = make_manager(tmp_path)
    manager.connect("saved-token")
    manager.disconnect()
    assert not manager.is_connected
    manager.reconnect()
    assert manager.is_connected


def test_disconnect_with_forget_clears_token(tmp_path):
    manager, secrets, _log = make_manager(tmp_path)
    manager.connect("token-1")
    manager.disconnect(forget_token=True)
    assert secrets.load() is None
    assert manager.has_saved_token is False
    assert FakeClient.instances[-1].closed is True
