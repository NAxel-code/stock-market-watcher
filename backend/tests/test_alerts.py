import pytest
from fastapi.testclient import TestClient

WS = {"X-Workspace-ID": "alerts-test-ws"}


def test_create_alert(client: TestClient) -> None:
    res = client.post("/api/v1/alerts", json={"ticker": "BBCA.JK", "target_price": 6300.0, "condition": "ABOVE"}, headers=WS)
    assert res.status_code == 200
    data = res.json()
    assert data["ticker"] == "BBCA.JK"
    assert data["target_price"] == 6300.0
    assert data["condition"] == "ABOVE"
    assert "id" in data


def test_list_alerts(client: TestClient) -> None:
    res = client.get("/api/v1/alerts", headers=WS)
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_delete_alert(client: TestClient) -> None:
    create_res = client.post("/api/v1/alerts", json={"ticker": "AAPL", "target_price": 250.0, "condition": "BELOW"}, headers=WS)
    alert_id = create_res.json()["id"]

    del_res = client.delete(f"/api/v1/alerts/{alert_id}", headers=WS)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "success"

    # Deleting again should 404
    del_res2 = client.delete(f"/api/v1/alerts/{alert_id}", headers=WS)
    assert del_res2.status_code == 404


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/api/v1/alerts", None),
        ("get", "/api/v1/alerts/triggered", None),
        ("post", "/api/v1/alerts", {"ticker": "AAPL", "target_price": 1.0, "condition": "ABOVE"}),
        ("get", "/api/v1/watchlist", None),
        ("post", "/api/v1/watchlist/items", {"ticker": "AAPL"}),
        ("post", "/api/v1/watchlist/sync", {"tickers": ["AAPL"]}),
        ("delete", "/api/v1/watchlist/items/AAPL", None),
    ],
)
def test_watchlist_and_alerts_refuse_the_shared_workspace(client: TestClient, method: str, path: str, body) -> None:
    """A3 (open question 1 of the review): with no login and no private workspace ID, a request would read or
    write the shared ws:default watchlist and alerts. It is refused instead, like holdings."""
    kwargs = {"json": body} if body is not None else {}
    res = getattr(client, method)(path, **kwargs)
    assert res.status_code == 401, (path, res.status_code)
