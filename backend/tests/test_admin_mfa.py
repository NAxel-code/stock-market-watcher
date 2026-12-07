"""A2: admin sign-in needs a one-time code, and only a two-factor token carries admin rights."""

import time
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core import security
from app.db.store import PersistenceStore

ADMIN_EMAIL = "admin@stockpulse.test"
ADMIN_PASSWORD = "correct-horse-battery"
TOTP_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    test_store = PersistenceStore(db_path=str(tmp_path / "mfa_test.db"))
    monkeypatch.setattr("app.db.store.store", test_store)
    monkeypatch.setattr("app.api.v1.auth.store", test_store)
    test_store.ensure_admin(ADMIN_EMAIL, security.hash_password(ADMIN_PASSWORD))
    return test_store


@pytest.fixture(autouse=True)
def totp_secret(monkeypatch):
    monkeypatch.setattr(security.settings, "admin_totp_secret", TOTP_SECRET)
    security.reset_totp_replay_cache()
    yield
    security.reset_totp_replay_cache()


def _code(offset_steps: int = 0) -> str:
    step = int(time.time()) // security.TOTP_STEP_SECONDS + offset_steps
    return security.totp_code(TOTP_SECRET, step)


def _admin_login(client: TestClient, otp: str | None) -> "object":
    body: dict[str, str] = {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    if otp is not None:
        body["otp"] = otp
    return client.post("/api/v1/auth/admin/login", json=body)


def test_totp_matches_rfc6238_vector() -> None:
    # RFC 6238 appendix B, SHA-1, T = 59 s -> step 1, secret "12345678901234567890".
    secret_b32 = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert security.totp_code(secret_b32, 1, digits=8) == "94287082"
    assert security.totp_code(secret_b32, 37037036, digits=8) == "07081804"


def test_admin_login_requires_code(client: TestClient, isolated_store) -> None:
    assert _admin_login(client, None).status_code == 422


def test_admin_login_rejects_wrong_code(client: TestClient, isolated_store) -> None:
    wrong = f"{(int(_code()) + 1) % 1_000_000:06d}"
    res = _admin_login(client, wrong)
    assert res.status_code == 401
    assert "code" in res.json()["detail"].lower()


def test_admin_login_accepts_current_and_adjacent_code(client: TestClient, isolated_store) -> None:
    assert _admin_login(client, _code()).status_code == 200
    security.reset_totp_replay_cache()
    assert _admin_login(client, _code(-1)).status_code == 200


def test_admin_login_rejects_stale_code(client: TestClient, isolated_store) -> None:
    assert _admin_login(client, _code(-3)).status_code == 401


def test_code_cannot_be_replayed(client: TestClient, isolated_store) -> None:
    code = _code()
    assert _admin_login(client, code).status_code == 200
    assert _admin_login(client, code).status_code == 401


def test_admin_login_refused_when_two_factor_not_configured(
    client: TestClient, isolated_store, monkeypatch
) -> None:
    monkeypatch.setattr(security.settings, "admin_totp_secret", "")
    res = _admin_login(client, "123456")
    assert res.status_code == 503
    assert "ADMIN_TOTP_SECRET" in res.json()["detail"]


def test_wrong_password_checked_before_code(client: TestClient, isolated_store) -> None:
    res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": ADMIN_EMAIL, "password": "wrong-password", "otp": _code()},
    )
    assert res.status_code == 401
    assert "password" in res.json()["detail"].lower()


def test_regular_login_does_not_grant_admin(client: TestClient, isolated_store) -> None:
    """Signing in on the normal page skips the code, so the token must not carry admin rights."""
    res = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert res.status_code == 200
    assert res.json()["user"]["role"] == "user"
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == "user"
    assert client.get("/api/v1/market/models", headers=headers).status_code == 403
    with patch("app.api.v1.stocks.yf_service.get_technical_desk") as mocked:
        assert client.get("/api/v1/stocks/AAPL/desk", headers=headers).status_code == 403
        mocked.assert_not_called()


def test_two_factor_token_grants_admin(client: TestClient, isolated_store) -> None:
    res = _admin_login(client, _code())
    assert res.json()["user"]["role"] == "admin"
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == "admin"


def test_hand_made_token_without_mfa_claim_is_not_admin(client: TestClient, isolated_store) -> None:
    admin = isolated_store.get_user_by_email(ADMIN_EMAIL)
    token = security.create_access_token(user_id=admin["id"], email=ADMIN_EMAIL, role="admin")
    res = client.get("/api/v1/market/models", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403
