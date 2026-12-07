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
