"""Stage 5 security review: each test is the reproduction of one confirmed fault (SEC1-SEC6)."""

import pytest
from fastapi.testclient import TestClient

from app.core import security
from app.db.store import PersistenceStore
from app.services import security_master

ADMIN_EMAIL = "admin@stockpulse.test"
ADMIN_PASSWORD = "correct-horse-battery"
TOTP_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # RFC 6238 test key
USER = {"email": "user@stockpulse.test", "password": "secret123"}


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch) -> PersistenceStore:
    test_store = PersistenceStore(db_path=str(tmp_path / "sec.db"))
    for target in ("app.db.store.store", "app.api.v1.auth.store", "app.api.v1.alerts.store", "app.api.v1.watchlist.store", "app.api.v1.portfolio.store"):
        monkeypatch.setattr(target, test_store)
    monkeypatch.setattr(security.settings, "admin_totp_secret", TOTP_SECRET)
    monkeypatch.setattr(security, "_last_admin_totp_step", -1)
    return test_store


def _register(client: TestClient, email: str = USER["email"], **extra) -> str:
    res = client.post("/api/v1/auth/register", json={**USER, "email": email, **extra})
    assert res.status_code == 200
    return res.json()["access_token"]


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _wrong_otp() -> str:
    now = [security.totp_code(TOTP_SECRET, at=security.time.time() + d) for d in (-30, 0, 30)]
    return next(c for c in ("000000", "111111", "222222", "333333") if c not in now)


# SEC1: guessing a password or a two-factor code has a limit
def test_sec1_repeated_wrong_passwords_are_blocked(client: TestClient) -> None:
    _register(client)
    codes = [client.post("/api/v1/auth/login", json={**USER, "password": f"guess-{i}"}).status_code for i in range(8)]
    assert codes[:5] == [401] * 5 and codes[5:] == [429] * 3
    # While blocked even the right password waits, so an answer does not confirm a guess.
    blocked = client.post("/api/v1/auth/login", json=USER)
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 0


def test_sec1_repeated_wrong_admin_codes_are_blocked(client: TestClient, store) -> None:
    store.ensure_admin(ADMIN_EMAIL, security.hash_password(ADMIN_PASSWORD))
    body = {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD, "otp": _wrong_otp()}
    assert [client.post("/api/v1/auth/admin/login", json=body).status_code for _ in range(7)][5:] == [429, 429]


def test_sec1_one_address_cannot_try_one_password_on_many_accounts(client: TestClient) -> None:
    codes = [
        client.post("/api/v1/auth/login", json={"email": f"u{i}@stockpulse.test", "password": "Password1"}).status_code
        for i in range(35)
    ]
    assert codes[0] == 401 and codes[-1] == 429


def test_sec1_a_successful_sign_in_clears_the_count(client: TestClient) -> None:
    _register(client)
    for _ in range(2):
        for i in range(4):
            assert client.post("/api/v1/auth/login", json={**USER, "password": f"typo-{i}"}).status_code == 401
        assert client.post("/api/v1/auth/login", json=USER).status_code == 200


# SEC2: shared market data cannot be rewritten or re-collected by the public
def test_sec2_public_cannot_rewrite_the_security_master(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(security_master, "_security_cache", dict(security_master.DEFAULT_SECURITIES))
    before = client.get("/api/v1/securities/AAPL").json()["name"]
    fake = {"ticker": "AAPL", "name": "Not Apple", "exchange": "US", "currency": "USD"}
    assert client.post("/api/v1/securities/master", json=fake).status_code == 401
    assert client.post("/api/v1/securities/master", json=fake, headers=_bearer(_register(client))).status_code == 403
    assert client.get("/api/v1/securities/AAPL").json()["name"] == before


def test_sec2_public_cannot_trigger_a_collection(client: TestClient, monkeypatch) -> None:
    ran: list[int] = []
    monkeypatch.setattr("app.services.data_collector.run_collection_cycle", lambda: ran.append(1) or {})
    assert client.post("/api/v1/market/collect").status_code == 401 and not ran
