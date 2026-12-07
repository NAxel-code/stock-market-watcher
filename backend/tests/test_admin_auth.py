"""Tests for admin/user roles, admin seeding, admin login, and admin-only Technical Desk."""

import sqlite3
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core import security
from app.core.exceptions import StockNotFoundError
from app.db.store import PersistenceStore

ADMIN_EMAIL = "admin@stockpulse.test"
ADMIN_PASSWORD = "correct-horse-battery"
TOTP_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # RFC 6238 test key "12345678901234567890"


@pytest.fixture(autouse=True)
def admin_totp(monkeypatch):
    monkeypatch.setattr(security.settings, "admin_totp_secret", TOTP_SECRET)
    monkeypatch.setattr(security, "_last_admin_totp_step", -1)


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    test_store = PersistenceStore(db_path=str(tmp_path / "admin_test.db"))
    monkeypatch.setattr("app.db.store.store", test_store)
    monkeypatch.setattr("app.api.v1.auth.store", test_store)
    return test_store


def _seed_admin(store: PersistenceStore) -> None:
    store.ensure_admin(ADMIN_EMAIL, security.hash_password(ADMIN_PASSWORD))


def _register_user(client: TestClient, email: str = "user@stockpulse.test") -> str:
    res = client.post("/api/v1/auth/register", json={"email": email, "password": "secret123"})
    assert res.status_code == 200
    return res.json()["access_token"]


def _admin_token(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD, "otp": security.totp_code(TOTP_SECRET)},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def test_legacy_db_gets_role_column(tmp_path) -> None:
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_file)
    conn.execute(
        "CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, "
        "password_hash TEXT NOT NULL, display_name TEXT, created_at TEXT NOT NULL)"
    )
    conn.execute("INSERT INTO users VALUES ('u1', 'old@x.test', 'h', 'old', '2026-01-01')")
    conn.commit()
    conn.close()

    store = PersistenceStore(db_path=str(db_file))
    user = store.get_user_by_id("u1")
    assert user is not None
    assert user["role"] == "user"


def test_seed_admin_creates_and_updates(isolated_store, monkeypatch) -> None:
    monkeypatch.setattr(security.settings, "admin_email", ADMIN_EMAIL)
    monkeypatch.setattr(security.settings, "admin_password", ADMIN_PASSWORD)
    assert security.seed_admin_from_settings(isolated_store) is True
    admin = isolated_store.get_user_by_email(ADMIN_EMAIL)
    assert admin["role"] == "admin"

    monkeypatch.setattr(security.settings, "admin_password", "another-long-password")
    assert security.seed_admin_from_settings(isolated_store) is True
    admin = isolated_store.get_user_by_email(ADMIN_EMAIL)
    assert security.verify_password("another-long-password", admin["password_hash"])


def test_seed_admin_promotes_existing_user(isolated_store, monkeypatch) -> None:
    isolated_store.create_user(ADMIN_EMAIL, security.hash_password("whatever1"))
    monkeypatch.setattr(security.settings, "admin_email", ADMIN_EMAIL)
    monkeypatch.setattr(security.settings, "admin_password", ADMIN_PASSWORD)
    security.seed_admin_from_settings(isolated_store)
    assert isolated_store.get_user_by_email(ADMIN_EMAIL)["role"] == "admin"


def test_seed_admin_rejects_short_password(isolated_store, monkeypatch) -> None:
    monkeypatch.setattr(security.settings, "admin_email", ADMIN_EMAIL)
    monkeypatch.setattr(security.settings, "admin_password", "short")
    assert security.seed_admin_from_settings(isolated_store) is False
    assert isolated_store.get_user_by_email(ADMIN_EMAIL) is None


def test_seed_admin_noop_without_env(isolated_store, monkeypatch) -> None:
    monkeypatch.setattr(security.settings, "admin_email", "")
    monkeypatch.setattr(security.settings, "admin_password", "")
    assert security.seed_admin_from_settings(isolated_store) is False


def test_register_is_always_user(client: TestClient, isolated_store) -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": "sneaky@stockpulse.test", "password": "secret123", "role": "admin"},
    )
    assert res.status_code == 200
    assert res.json()["user"]["role"] == "user"
    assert isolated_store.get_user_by_email("sneaky@stockpulse.test")["role"] == "user"


def test_admin_login_rejects_user(client: TestClient, isolated_store) -> None:
    _register_user(client)
    res = client.post("/api/v1/auth/admin/login", json={"email": "user@stockpulse.test", "password": "secret123", "otp": "000000"})
    assert res.status_code == 403


def test_admin_login_rejects_wrong_password(client: TestClient, isolated_store) -> None:
    _seed_admin(isolated_store)
    res = client.post("/api/v1/auth/admin/login", json={"email": ADMIN_EMAIL, "password": "wrong-password", "otp": "000000"})
    assert res.status_code == 401


def test_admin_login_accepts_admin_and_me_has_role(client: TestClient, isolated_store) -> None:
    _seed_admin(isolated_store)
    token = _admin_token(client)
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "admin"


def test_user_login_returns_role(client: TestClient, isolated_store) -> None:
    _register_user(client)
    res = client.post("/api/v1/auth/login", json={"email": "user@stockpulse.test", "password": "secret123"})
    assert res.status_code == 200
    assert res.json()["user"]["role"] == "user"


def test_user_login_refuses_admin_account(client: TestClient, isolated_store) -> None:
    """A2: the public sign-in must not hand out admin tokens without the second factor."""
    _seed_admin(isolated_store)
    res = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert res.status_code == 403


def test_totp_matches_rfc6238_vector() -> None:
    assert security.totp_code(TOTP_SECRET, at=59) == "287082"
    assert security.totp_code(TOTP_SECRET, at=1111111109) == "081804"


def test_admin_login_requires_valid_otp(client: TestClient, isolated_store) -> None:
    _seed_admin(isolated_store)
    body = {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    assert client.post("/api/v1/auth/admin/login", json=body).status_code == 422
    wrong = "000000" if security.totp_code(TOTP_SECRET) != "000000" else "111111"
    assert client.post("/api/v1/auth/admin/login", json={**body, "otp": wrong}).status_code == 401


def test_admin_login_rejects_replayed_otp(client: TestClient, isolated_store) -> None:
    _seed_admin(isolated_store)
    _admin_token(client)
    body = {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD, "otp": security.totp_code(TOTP_SECRET)}
    assert client.post("/api/v1/auth/admin/login", json=body).status_code == 401


def test_admin_login_closed_without_totp_secret(client: TestClient, isolated_store, monkeypatch) -> None:
    _seed_admin(isolated_store)
    monkeypatch.setattr(security.settings, "admin_totp_secret", "")
    body = {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD, "otp": "123456"}
    assert client.post("/api/v1/auth/admin/login", json=body).status_code == 503


@pytest.mark.parametrize("path,target", [
    ("/api/v1/stocks/AAPL/desk", "get_technical_desk"),
    ("/api/v1/stocks/AAPL/backtest", "get_technical_desk_backtest"),
])
def test_desk_endpoints_require_admin(client: TestClient, isolated_store, path: str, target: str) -> None:
    _seed_admin(isolated_store)
    user_token = _register_user(client)
    admin_token = _admin_token(client)

    with patch(f"app.api.v1.stocks.yf_service.{target}", side_effect=StockNotFoundError("AAPL")) as mocked:
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"Authorization": f"Bearer {user_token}"}).status_code == 403
        mocked.assert_not_called()
        # Admin passes the guard and reaches the service (which raises 404 here).
        assert client.get(path, headers={"Authorization": f"Bearer {admin_token}"}).status_code == 404
        mocked.assert_called_once()


def test_demoted_admin_loses_desk_access(client: TestClient, isolated_store) -> None:
    _seed_admin(isolated_store)
    token = _admin_token(client)
    admin = isolated_store.get_user_by_email(ADMIN_EMAIL)
    isolated_store.set_user_role(admin["id"], "user")
    res = client.get("/api/v1/stocks/AAPL/desk", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403


def test_models_requires_admin(client, isolated_store) -> None:
    """A1: trend signals and portfolio totals are not served to the public."""
    _seed_admin(isolated_store)
    user_token = _register_user(client)
    admin_token = _admin_token(client)

    assert client.get("/api/v1/market/models").status_code == 401
    assert client.get("/api/v1/market/models", headers={"Authorization": f"Bearer {user_token}"}).status_code == 403

    with patch("app.services.intelligence.get_live_models_overview", return_value={"base_currency": "USD"}):
        res = client.get("/api/v1/market/models", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    assert "private" in res.headers.get("cache-control", "")
