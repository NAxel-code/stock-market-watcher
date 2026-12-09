"""CI #41 phase 4: a hosted deployment (Vercel production or preview) never signs sessions with a throwaway key."""

import pytest

from app.core import security


@pytest.fixture(autouse=True)
def _no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(security.settings, "jwt_secret_key", "")
    monkeypatch.setattr(security, "_EPHEMERAL_DEV_SECRET", None)


@pytest.mark.parametrize("env", ["production", "preview"])
def test_a_hosted_deployment_without_jwt_secret_key_refuses_to_sign(monkeypatch: pytest.MonkeyPatch, env: str) -> None:
    monkeypatch.setenv("VERCEL_ENV", env)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        security.create_access_token("u1", "a@example.com")


def test_local_development_still_gets_an_ephemeral_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VERCEL_ENV", raising=False)
    token = security.create_access_token("u1", "a@example.com")
    assert security.decode_access_token(token)["id"] == "u1"


def test_a_hosted_deployment_with_the_key_signs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setattr(security.settings, "jwt_secret_key", "test-only-signing-key")
    token = security.create_access_token("u1", "a@example.com")
    assert security.decode_access_token(token)["id"] == "u1"
