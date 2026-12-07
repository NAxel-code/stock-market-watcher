"""Stage 0 access fixes: private holdings (A3) and stream tickets instead of tokens in URLs (A4)."""

import pytest
from fastapi.testclient import TestClient

from app.db.store import PersistenceStore


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    test_store = PersistenceStore(db_path=str(tmp_path / "stage0.db"))
    monkeypatch.setattr("app.db.store.store", test_store)
    monkeypatch.setattr("app.api.v1.auth.store", test_store)
    monkeypatch.setattr("app.api.v1.portfolio.store", test_store)
    return test_store


HOLDING = {
    "id": "custom-1",
    "ticker": "AAPL",
    "company_name": "Apple Inc.",
    "exchange": "US",
    "asset_type": "EQUITY",
    "shares": 15,
    "lot_size": 1,
    "cost_basis": 200.0,
    "currency": "USD",
}


@pytest.mark.parametrize("headers", [{}, {"X-Workspace-ID": "default"}])
def test_holdings_refuse_the_shared_default_workspace(client: TestClient, isolated_store, headers) -> None:
    """A3: no login and no private workspace means no holdings, read or write."""
    assert client.get("/api/v1/portfolio/holdings", headers=headers).status_code == 401
    assert client.post("/api/v1/portfolio/holdings", json=HOLDING, headers=headers).status_code == 401
    assert client.put("/api/v1/portfolio/holdings", json={"holdings": [HOLDING]}, headers=headers).status_code == 401
    assert client.delete("/api/v1/portfolio/holdings/custom-1", headers=headers).status_code == 401
    assert client.post("/api/v1/portfolio/holdings/reset", headers=headers).status_code == 401


def test_each_workspace_gets_its_own_private_copy(client: TestClient, isolated_store) -> None:
    a = {"X-Workspace-ID": "ws-visitor-a"}
    b = {"X-Workspace-ID": "ws-visitor-b"}
    assert len(client.get("/api/v1/portfolio/holdings", headers=a).json()) > 0
    client.put("/api/v1/portfolio/holdings", json={"holdings": [HOLDING]}, headers=a)

    assert [h["ticker"] for h in client.get("/api/v1/portfolio/holdings", headers=a).json()] == ["AAPL"]
    assert "custom-1" not in [h["id"] for h in client.get("/api/v1/portfolio/holdings", headers=b).json()]


def test_sample_portfolio_stays_public(client: TestClient) -> None:
    assert client.get("/api/v1/portfolio/default").status_code == 200


# --- A4: no login token in the stream URL -------------------------------------------------

from unittest.mock import patch  # noqa: E402

from app.core import security  # noqa: E402
from app.models.schemas import FXRatesResponse  # noqa: E402


def _register(client: TestClient) -> str:
    res = client.post("/api/v1/auth/register", json={"email": "stream@x.test", "password": "secret123"})
    assert res.status_code == 200
    return res.json()["access_token"]


def _open_stream(client: TestClient, query: str):
    fx = FXRatesResponse(rates=[], as_of="2026-12-07T00:00:00Z")
    with (
        patch("app.api.v1.stream.yf_service.get_batch_quotes", return_value=[]),
        patch("app.api.v1.stream.yf_service.get_live_fx_rates", return_value=fx),
    ):
        return client.get(f"/api/v1/stream/quotes?tickers=AAPL&oneshot=true{query}")


def test_stream_ticket_requires_an_owner(client: TestClient, isolated_store) -> None:
    assert client.post("/api/v1/stream/ticket").status_code == 401


def test_stream_ticket_is_scoped_to_the_user_and_short_lived(client: TestClient, isolated_store) -> None:
    token = _register(client)
    res = client.post("/api/v1/stream/ticket", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert body["expires_in"] <= 300
    assert body["ticket"] != token
    user_id = security.decode_access_token(token)["id"]
    assert security.decode_stream_ticket(body["ticket"]) == f"user:{user_id}"


def test_guest_workspace_gets_a_ticket_too(client: TestClient, isolated_store) -> None:
    res = client.post("/api/v1/stream/ticket", headers={"X-Workspace-ID": "ws-visitor-a"})
    assert res.status_code == 200
    assert security.decode_stream_ticket(res.json()["ticket"]) == "ws:ws-visitor-a"


def test_ticket_is_not_a_login_token(client: TestClient, isolated_store) -> None:
    token = _register(client)
    ticket = client.post("/api/v1/stream/ticket", headers={"Authorization": f"Bearer {token}"}).json()["ticket"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {ticket}"}).status_code == 401


def test_stream_accepts_tickets_not_login_tokens(client: TestClient, isolated_store) -> None:
    token = _register(client)
    ticket = client.post("/api/v1/stream/ticket", headers={"Authorization": f"Bearer {token}"}).json()["ticket"]

    assert _open_stream(client, f"&ticket={ticket}").status_code == 200
    assert _open_stream(client, f"&ticket={token}").status_code == 401
    assert _open_stream(client, "&ticket=not-a-ticket").status_code == 401
    # The old ?token= parameter no longer identifies anyone; the stream stays anonymous.
    assert _open_stream(client, f"&token={token}").status_code == 200
    assert _open_stream(client, "").status_code == 200
