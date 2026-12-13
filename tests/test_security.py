import os
import stat
import sys

from omnireach.core.security import SecretStore, mask_token


def test_round_trip_and_file_mode(tmp_path):
    store = SecretStore(tmp_path / "token.enc", tmp_path / "secret.key")
    store.save("token-abc-123")
    assert store.load() == "token-abc-123"

    encrypted = (tmp_path / "token.enc").read_bytes()
    assert b"token-abc-123" not in encrypted

    if os.name != "nt":
        mode = stat.S_IMODE(tmp_path.joinpath("secret.key").stat().st_mode)
        assert mode == 0o600


def test_missing_secret_returns_none(tmp_path):
    store = SecretStore(tmp_path / "token.enc", tmp_path / "secret.key")
    assert store.load() is None


def test_clear_removes_token_but_keeps_key(tmp_path):
    store = SecretStore(tmp_path / "token.enc", tmp_path / "secret.key")
    store.save("x")
    store.clear()
    assert store.load() is None
    assert (tmp_path / "secret.key").exists()


def test_corrupted_secret_does_not_raise(tmp_path):
    store = SecretStore(tmp_path / "token.enc", tmp_path / "secret.key")
    store.save("x")
    (tmp_path / "token.enc").write_bytes(b"garbage")
    assert store.load() is None


def test_mask_token():
    assert mask_token("") == "—"
    assert mask_token(None) == "—"
    assert mask_token("short") == "*****"
    assert mask_token("abcdefghijkl") == "abcd…ijkl"
