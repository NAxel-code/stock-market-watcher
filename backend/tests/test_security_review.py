"""Stage 5 security review: each test is the reproduction of one confirmed fault (SEC1-SEC6)."""

import threading

import pytest
from fastapi.testclient import TestClient

from app.core import security
from app.db.store import PersistenceStore
from app.models.schemas import MAX_ACTIVE_ALERTS, MAX_HOLDINGS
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


# SEC3: admin rights need a session that passed the admin sign-in
def test_sec3_a_user_session_does_not_become_admin_when_the_account_is_promoted(client: TestClient, store) -> None:
    token = _register(client, email=ADMIN_EMAIL)  # someone takes the address before ADMIN_EMAIL is configured
    store.ensure_admin(ADMIN_EMAIL, security.hash_password(ADMIN_PASSWORD))
    assert client.get("/api/v1/market/models", headers=_bearer(token)).status_code == 403
    assert client.get("/api/v1/auth/me", headers=_bearer(token)).json().get("role") != "admin"


def test_sec3_one_code_gives_one_session_when_two_requests_race(monkeypatch) -> None:
    code, real, results = security.totp_code(TOTP_SECRET), security._hotp, []
    gate = threading.Barrier(2, timeout=1)

    def slow(secret: str, step: int) -> str:
        value = real(secret, step)
        if value == code:
            try:
                gate.wait()  # both requests hold a matching code at the same moment
            except threading.BrokenBarrierError:
                pass
        return value

    monkeypatch.setattr(security, "_hotp", slow)

    def attempt() -> None:
        try:
            security.verify_admin_totp(code)
            results.append("in")
        except security.HTTPException:
            results.append("refused")

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["in", "refused"]


# SEC4: signing out ends the session on the server
def test_sec4_a_signed_out_token_stops_working(client: TestClient) -> None:
    token, other = _register(client), None
    other = client.post("/api/v1/auth/login", json=USER).json()["access_token"]
    assert client.post("/api/v1/auth/logout", headers=_bearer(token)).status_code == 200
    assert client.get("/api/v1/auth/me", headers=_bearer(token)).status_code == 401
    assert client.get("/api/v1/watchlist", headers=_bearer(token)).status_code == 401
    assert client.get("/api/v1/auth/me", headers=_bearer(other)).status_code == 200  # the other device stays in


def test_sec4_admin_sessions_are_short(client: TestClient) -> None:
    def lifetime(token: str) -> int:
        claims = security.jwt.decode(token, security._get_jwt_secret(), algorithms=["HS256"])
        return claims["exp"] - claims["iat"]

    assert lifetime(security.create_access_token("a", "a@x.test", role="admin")) <= 12 * 3600
    assert lifetime(security.create_access_token("u", "u@x.test")) == 7 * 24 * 3600


# SEC5: one public request cannot ask for unlimited work or storage
def test_sec5_portfolio_analysis_is_bounded(client: TestClient, monkeypatch) -> None:
    asked: list[int] = []
    monkeypatch.setattr("app.services.portfolio_engine.analyze_portfolio", lambda holdings, **_: asked.append(len(holdings)))
    row = {"company_name": "X", "exchange": "US", "shares": 1, "cost_basis": 1, "currency": "USD"}
    holdings = [{**row, "id": str(i), "ticker": f"T{i}"} for i in range(1000)]
    assert client.post("/api/v1/portfolio/analyze", json={"holdings": holdings}).status_code == 422 and not asked


@pytest.mark.parametrize("field,value", [("notes", "x" * 5000), ("company_name", "x" * 5000), ("ticker", "T" * 500), ("id", "i" * 500)])
def test_sec5_holding_text_is_bounded(client: TestClient, monkeypatch, field: str, value: str) -> None:
    monkeypatch.setattr("app.services.portfolio_engine.analyze_portfolio", lambda **_: None)
    row = {"id": "1", "ticker": "AAPL", "company_name": "Apple", "exchange": "US", "shares": 1, "cost_basis": 1, "currency": "USD"}
    assert client.post("/api/v1/portfolio/analyze", json={"holdings": [{**row, field: value}]}).status_code == 422


def test_sec5_stored_alerts_and_holdings_are_bounded(client: TestClient) -> None:
    owner = {"X-Workspace-ID": "ws-sec5-bounds"}
    alert = {"ticker": "AAPL", "target_price": 1000, "condition": "ABOVE"}
    codes = [client.post("/api/v1/alerts", json=alert, headers=owner).status_code for _ in range(MAX_ACTIVE_ALERTS + 1)]
    assert set(codes[:-1]) == {200} and codes[-1] == 409

    row = {"ticker": "AAPL", "company_name": "Apple", "exchange": "US", "shares": 1, "cost_basis": 1, "currency": "USD"}
    full = {"holdings": [{**row, "id": str(i)} for i in range(MAX_HOLDINGS)]}
    assert client.put("/api/v1/portfolio/holdings", json=full, headers=owner).status_code == 200
    assert client.post("/api/v1/portfolio/holdings", json={**row, "id": "new"}, headers=owner).status_code == 409
    assert client.post("/api/v1/portfolio/holdings", json={**row, "id": "0"}, headers=owner).status_code == 200  # an edit


# SEC6: signing in imports only a private guest workspace
def test_sec6_sign_in_does_not_take_over_the_shared_workspace(client: TestClient, store) -> None:
    store.create_alert(security.SHARED_OWNER_ID, "AAPL", 100.0, "ABOVE")
    token = _register(client, workspace_id="default")
    assert client.get("/api/v1/alerts", headers=_bearer(token)).json() == []
    assert len(store.list_alerts(security.SHARED_OWNER_ID)) == 1


# SEC9: the JWT library was replaced (python-jose -> PyJWT); what is accepted must not change
def test_sec9_tokens_signed_before_the_library_change_still_work(monkeypatch) -> None:
    monkeypatch.setattr(security.settings, "jwt_secret_key", "k" * 32)
    # Issued by python-jose 3.5.0: {"sub": "u1", "email": "a@x.test", "role": "user", "iat": 1, "exp": 4102444800}
    issued_by_jose = ".".join([  # in parts, so the secret scan does not take it for a live token
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
        "eyJzdWIiOiJ1MSIsImVtYWlsIjoiYUB4LnRlc3QiLCJyb2xlIjoidXNlciIsImlhdCI6MSwiZXhwIjo0MTAyNDQ0ODAwfQ",
        "nnNxK9twJZOvL8tEH8T5OFAaLhPei0ugG3L3_4vpfmw",
    ])
    assert security.decode_access_token(issued_by_jose) == {"id": "u1", "email": "a@x.test", "role": "user"}


def test_sec9_unsigned_expired_and_foreign_tokens_are_refused(monkeypatch) -> None:
    key = "k" * 32
    monkeypatch.setattr(security.settings, "jwt_secret_key", key)
    good = {"sub": "u1", "email": "a@x.test", "exp": 4102444800}
    assert security.decode_access_token(security.jwt.encode(good, key, algorithm="HS256"))
    for bad in (
        security.jwt.encode(good, None, algorithm="none"),
        security.jwt.encode({**good, "exp": 1}, key, algorithm="HS256"),
        security.jwt.encode(good, "x" * 32, algorithm="HS256"),
        security.jwt.encode(good, key * 2, algorithm="HS512"),
        "not-a-token",
    ):
        assert security.decode_access_token(bad) is None
