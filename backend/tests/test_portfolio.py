"""Unit and integration tests for Portfolio Engine and Router."""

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

    # Check attribution decomposition: unrealized_pnl == stock_move + fx_move - fees (fees isolated from FX!)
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

    # Check 30% US Withholding Tax applied to US holdings
    nvda_perf = next((h for h in analysis.holdings if h.holding.ticker == "NVDA"), None)
    assert nvda_perf is not None
    assert nvda_perf.is_us_situs is True
    assert nvda_perf.us_withholding_tax_applied is True
    assert nvda_perf.est_annual_dividend_net < nvda_perf.est_annual_dividend_gross

    # Check ID holding (BBCA.JK) has 20% ID withholding tax by default
    bbca_perf = next((h for h in analysis.holdings if h.holding.ticker == "BBCA.JK"), None)
    assert bbca_perf is not None
    assert bbca_perf.id_withholding_tax_applied is True
    assert bbca_perf.dividend_tax_rate_pct == 20.0
    assert bbca_perf.est_annual_dividend_net < bbca_perf.est_annual_dividend_gross

    # Check SG holding (DBS) has 0% withholding tax (net == gross)
    dbs_perf = next((h for h in analysis.holdings if h.holding.ticker == "D05.SI"), None)
    assert dbs_perf is not None
    assert dbs_perf.is_us_situs is False
    assert dbs_perf.us_withholding_tax_applied is False
    assert dbs_perf.est_annual_dividend_net == dbs_perf.est_annual_dividend_gross

    # Check US Estate Tax tracker
    assert analysis.risk.us_estate_tax_limit_usd == 60000.0
    assert analysis.risk.us_estate_tax_exposure_usd > 0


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
    response = client.get("/api/v1/portfolio/analyze?base_currency=SGD")
    assert response.status_code == 200
    data = response.json()
    assert data["base_currency"] == "SGD"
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
        json={"base_currency": "SGD", "holdings": custom_holdings},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["holdings"]) == 1
    assert data["holdings"][0]["holding"]["ticker"] == "AAPL"


def test_modified_dietz_and_twrr_and_track_record_endpoints():
    from datetime import date
    from app.services.portfolio_engine import compute_modified_dietz_return, compute_twrr_from_periods

    # Start $10,000, deposit $10,000 halfway through, end $22,000 -> gain = $2,000 on avg capital $15,000 = +13.33%
    md = compute_modified_dietz_return(
        start_value=10_000.0,
        end_value=22_000.0,
        cashflows=[(date(2026, 7, 2), 10_000.0)],
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    assert md is not None
    assert 13.0 <= md <= 13.6

    # TWRR: +10% in P1, then +10% in P2 -> +21.0%
    twrr = compute_twrr_from_periods([(100.0, 0.0, 110.0), (110.0, 100.0, 231.0)])
    assert twrr == 21.0

    headers = {"X-Workspace-ID": "ws-test-track-record"}
    cf_resp = client.post(
        "/api/v1/portfolio/cashflows",
        headers=headers,
        json={"id": "cf-1", "flow_date": "2026-06-01", "flow_type": "DEPOSIT", "amount": 5000.0, "currency": "SGD"},
    )
    assert cf_resp.status_code == 200

    div_resp = client.post(
        "/api/v1/portfolio/dividends",
        headers=headers,
        json={"id": "div-1", "ticker": "BBCA.JK", "pay_date": "2026-06-15", "gross_amount": 1000000.0, "currency": "IDR", "net_amount": 800000.0},
    )
    assert div_resp.status_code == 200
    assert div_resp.json()["tax_rate_pct"] == 20.0
    assert div_resp.json()["net_amount"] == 800000.0

    # Cleanup
    client.delete("/api/v1/portfolio/cashflows/cf-1", headers=headers)
    client.delete("/api/v1/portfolio/dividends/div-1", headers=headers)
