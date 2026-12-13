import requests

from omnireach.core.rubika import RubikaClient, RubikaError


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, url, json=None, timeout=None):
        self.calls.append((url, json))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def close(self):
        pass


def client_with(*responses):
    session = FakeSession(responses)
    return RubikaClient("secret-token", session=session), session


def test_get_me_handles_data_envelope():
    client, session = client_with(
        FakeResponse({"status": "OK", "data": {"bot": {"bot_title": "MyBot", "username": "my_bot"}}})
    )
    bot = client.get_me()
    assert bot["bot_title"] == "MyBot"
    url, payload = session.calls[0]
    assert url == "https://botapi.rubika.ir/v3/secret-token/getMe"
    assert payload == {}


def test_get_me_handles_flat_envelope():
    client, _ = client_with(FakeResponse({"bot": {"bot_title": "Flat"}}))
    assert client.get_me()["bot_title"] == "Flat"


def test_send_message_returns_message_id():
    client, session = client_with(
        FakeResponse({"status": "OK", "data": {"message_id": "123"}})
    )
    assert client.send_text("chat-1", "سلام") == "123"
    url, payload = session.calls[0]
    assert url.endswith("/sendMessage")
    assert payload == {"chat_id": "chat-1", "text": "سلام"}


def test_api_error_status_becomes_transport_error():
    client, _ = client_with(
        FakeResponse({"status": "INVALID_TOKEN", "message": "token is wrong"})
    )
    try:
        client.get_me()
        raise AssertionError("expected RubikaError")
    except RubikaError as exc:
        assert "INVALID_TOKEN" in str(exc)
        assert "token is wrong" in str(exc)
        assert "secret-token" not in str(exc)  # token must never leak


def test_network_error_is_friendly_and_does_not_leak_token():
    client, _ = client_with(requests.ConnectionError("boom"))
    try:
        client.get_me()
        raise AssertionError("expected RubikaError")
    except RubikaError as exc:
        assert "ارتباط" in str(exc)
        assert "secret-token" not in str(exc)


def test_timeout_is_reported():
    client, _ = client_with(requests.Timeout("slow"))
    try:
        client.get_me()
        raise AssertionError("expected RubikaError")
    except RubikaError as exc:
        assert "Timeout" in str(exc)


def test_server_error_status_is_reported():
    client, _ = client_with(FakeResponse({}, status_code=502))
    try:
        client.get_me()
        raise AssertionError("expected RubikaError")
    except RubikaError as exc:
        assert "در دسترس" in str(exc)


def test_invalid_json_is_reported():
    client, _ = client_with(FakeResponse(ValueError("bad json")))
    try:
        client.get_me()
        raise AssertionError("expected RubikaError")
    except RubikaError:
        pass


def test_send_text_requires_chat_id_and_text():
    client, session = client_with()
    for args in (("", "hello"), ("chat", "   ")):
        try:
            client.send_text(*args)
            raise AssertionError("expected RubikaError")
        except RubikaError:
            pass
    assert session.calls == []


def test_send_text_without_message_id_is_an_error():
    client, _ = client_with(FakeResponse({"status": "OK", "data": {}}))
    try:
        client.send_text("chat", "hi")
        raise AssertionError("expected RubikaError")
    except RubikaError as exc:
        assert "message_id" in str(exc)


def test_empty_token_is_rejected():
    try:
        RubikaClient("  ")
        raise AssertionError("expected RubikaError")
    except RubikaError:
        pass


def test_get_updates_returns_updates_and_offset():
    client, session = client_with(
        FakeResponse({"status": "OK", "data": {"updates": [{"type": "NewMessage"}], "next_offset_id": "77"}})
    )
    updates, offset = client.get_updates("70", limit=10)
    assert updates == [{"type": "NewMessage"}] and offset == "77"
    assert session.calls[0][1] == {"limit": 10, "offset_id": "70"}
