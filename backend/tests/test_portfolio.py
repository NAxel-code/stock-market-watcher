"""Unit and integration tests for Portfolio Watcher Engine and Router."""

from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import PortfolioHoldingItem
from app.services import portfolio_engine

client = TestClient(app)


def test_analyze_portfolio_service_default():
    analysis = portfolio_engine.analyze_portfolio(
        holdings=portfolio_engine.DEFAULT_INSTITUTIONAL_PORTFOLIO,
        base_currency="SGD",
    )
    assert analysis is not None
    assert analysis.base_currency == "SGD"
    assert analysis.total_value_base > 0
    assert analysis.total_cost_base > 0
    assert len(analysis.holdings) == len(portfolio_engine.DEFAULT_INSTITUTIONAL_PORTFOLIO)

    # Check Stock vs FX split: unrealized_pnl == stock_move + fx_move - fees (fees isolated from FX)
    assert analysis.total_fees_base > 0
    assert abs(
        analysis.unrealized_pnl_base
        - (analysis.total_stock_move_pnl_base + analysis.total_fx_move_pnl_base - analysis.total_fees_base)
    ) < 1.0

    # Check allocation breakdown
    assert "US" in analysis.allocation.by_country
    assert "SG" in analysis.allocation.by_country
    assert "ID" in analysis.allocation.by_country
    assert "USD" in analysis.allocation.by_currency


def test_analyze_portfolio_usd_currency():
    analysis = portfolio_engine.analyze_portfolio(
        holdings=portfolio_engine.DEFAULT_INSTITUTIONAL_PORTFOLIO,
        base_currency="USD",
    )
    assert analysis.base_currency == "USD"
    assert analysis.total_value_base > 0


def test_get_default_portfolio_api():
    response = client.get("/api/v1/portfolio/default")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 4
    assert any(item["ticker"] == "NVDA" for item in data)
    assert any(item["ticker"] == "D05.SI" for item in data)


def test_get_portfolio_analyze_api():
    response = client.get("/api/v1/portfolio/analyze?base_currency=USD")
    assert response.status_code == 200
    data = response.json()
    assert data["base_currency"] == "USD"
    assert "total_value_base" in data
    assert "holdings" in data
    assert "allocation" in data
    assert "risk" in data


def test_post_portfolio_analyze_custom():
    custom_holdings = [
        PortfolioHoldingItem(
            id="custom-1",
            ticker="AAPL",
            company_name="Apple Inc.",
            exchange="US",
            asset_type="EQUITY",
            shares=50.0,
            cost_basis=150.0,
            currency="USD",
            country="US",
            sector="Technology",
        ).model_dump()
    ]
    response = client.post(
        "/api/v1/portfolio/analyze",
        json={"base_currency": "USD", "holdings": custom_holdings},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["holdings"]) == 1
    assert data["holdings"][0]["holding"]["ticker"] == "AAPL"
