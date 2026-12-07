"""Stage 2 portfolio fixes: B4 risk from history, B5 caps on single stocks, B6 whole-portfolio maths."""

from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from app.core.exceptions import StockNotFoundError
from app.models.schemas import HistoryPoint, PortfolioHoldingItem, StockHistoryResponse
from app.services import portfolio_engine

DAYS = pd.bdate_range("2025-12-08", periods=250)


def _history(closes: np.ndarray, ticker: str) -> StockHistoryResponse:
    pts = [HistoryPoint(timestamp=d.isoformat(), open=c, high=c, low=c, close=c, volume=0) for d, c in zip(DAYS, closes, strict=True)]
    return StockHistoryResponse(ticker=ticker, period="1y", data=pts)


def _series(seed: int, drift: float = 0.0004, vol: float = 0.01) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return 100 * np.cumprod(1 + rng.normal(drift, vol, len(DAYS)))


def _holding(ticker: str, shares: float, cost: float, asset_type: str = "EQUITY") -> PortfolioHoldingItem:
    return PortfolioHoldingItem(id=ticker, ticker=ticker, company_name=ticker, exchange="US", asset_type=asset_type,
                                shares=shares, cost_basis=cost, currency="USD", country="US", sector="X")


def _fake_history(series: dict[str, np.ndarray]):
    def get_history(ticker: str, period: str = "1y") -> StockHistoryResponse:
        if ticker not in series:
            raise StockNotFoundError(ticker)
        return _history(series[ticker], ticker)
    return get_history


def _analyze(holdings, series, **kw):
    with (
        patch("app.services.portfolio_engine.yf_service.get_batch_quotes", return_value=[]),
        patch("app.services.portfolio_engine.data_collector.convert_fx",
              side_effect=lambda amount, frm, to: {"converted_amount": amount, "rate": 1.0}),
        patch("app.services.portfolio_engine.yf_service.get_history", side_effect=_fake_history(series)),
    ):
        return portfolio_engine.analyze_portfolio(holdings, "USD", **kw)


def test_risk_depends_on_the_holdings() -> None:
    bench = {"VWRA.L": _series(1), "^STI": _series(2), "^GSPC": _series(3), "^IRX": np.full(len(DAYS), 4.0)}
    calm = _analyze([_holding("AAA", 10, 100)], {**bench, "AAA": _series(4, vol=0.005)})
    wild = _analyze([_holding("BBB", 10, 100)], {**bench, "BBB": _series(5, vol=0.03)})
    assert calm.risk.annualized_volatility < wild.risk.annualized_volatility
    assert calm.risk.portfolio_beta != wild.risk.portfolio_beta
    assert calm.risk.max_drawdown is not None and calm.risk.max_drawdown <= 0
    assert calm.benchmark_comparison["vwra_all_world_1y_return_pct"] == pytest.approx(
        (bench["VWRA.L"][-1] / bench["VWRA.L"][0] - 1) * 100, abs=0.01)


def test_missing_history_leaves_risk_empty() -> None:
    res = _analyze([_holding("AAA", 10, 100)], {})
    assert res.risk.portfolio_beta is None and res.risk.annualized_volatility is None
    assert res.risk.sharpe_ratio is None and res.benchmark_comparison["sti_1y_return_pct"] is None


def test_caps_apply_to_single_stocks_only() -> None:
    res = _analyze([_holding("AAA", 10, 100), _holding("VWRA.L", 90, 100, asset_type="ETF")], {})
    by = {p.holding.ticker: p for p in res.holdings}
    assert by["VWRA.L"].weight_percent == 90.0
    assert not by["VWRA.L"].is_above_8pct_cap and not by["VWRA.L"].is_above_12pct_trim
    assert by["AAA"].is_above_8pct_cap
    assert all("VWRA.L" not in w for w in res.risk.position_cap_warnings)


def _sg(ticker: str, shares: float, asset_type: str = "EQUITY") -> PortfolioHoldingItem:
    return PortfolioHoldingItem(id=ticker, ticker=ticker, company_name=ticker, exchange="SGX", asset_type=asset_type,
                                shares=shares, cost_basis=1.0, currency="SGD", country="SG", sector="X")


def test_market_filter_shows_the_slice_with_whole_portfolio_weights() -> None:
    holdings = [_holding("AAPL", 9, 100), _sg("ES3.SI", 50, "ETF"), _sg("D05.SI", 50)]  # values 900, 50, 50
    whole = _analyze(holdings, {})
    sgx = _analyze(holdings, {}, market="SGX")
    assert sgx.total_value_base == whole.total_value_base == 1000
    assert [p.holding.ticker for p in sgx.holdings] == ["ES3.SI", "D05.SI"]
    assert {p.holding.ticker: p.weight_percent for p in sgx.holdings} == {"ES3.SI": 5.0, "D05.SI": 5.0}
    assert (sgx.market, sgx.market_value_base, sgx.market_weight_percent) == ("SGX", 100, 10.0)
    assert whole.market is None and whole.market_value_base is None


def test_analyze_endpoint_takes_a_market(client) -> None:
    body = {"base_currency": "USD", "market": "IDX", "holdings": [_holding("AAPL", 1, 1).model_dump()]}
    canned = _analyze([_holding("AAPL", 1, 1)], {})
    with patch("app.services.portfolio_engine.analyze_portfolio", return_value=canned) as run:
        assert client.post("/api/v1/portfolio/analyze", json=body).status_code == 200
    assert run.call_args.kwargs["market"] == "IDX"


def test_cost_uses_the_fx_close_on_the_purchase_date() -> None:
    h = _sg("D05.SI", 100).model_copy(update={"purchase_date": "2023-11-20", "cost_basis": 30.0})
    with patch("app.services.portfolio_engine.fx.historical_rate", return_value=0.74) as hist:
        res = _analyze([h], {})
    assert hist.call_args.args == ("SGD", "USD", __import__("datetime").date(2023, 11, 20))
    p = res.holdings[0]
    assert p.cost_value_base == round(100 * 30.0 * 0.74, 2) and res.cost_fx_note is None


def test_missing_purchase_date_is_reported_not_hidden() -> None:
    res = _analyze([_sg("D05.SI", 100)], {})
    assert "D05.SI" in res.cost_fx_note and "no purchase date" in res.cost_fx_note
