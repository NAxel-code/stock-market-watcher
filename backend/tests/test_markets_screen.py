"""Tests for the Markets Screen service and endpoint: every figure is live or left out (Stage 2)."""

from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import HistoryPoint, StockHistoryResponse, StockQuoteResponse
from app.services import markets_screen

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clear():
    markets_screen._overview_cache.clear()
    yield
    markets_screen._overview_cache.clear()


def _quote(ticker: str, price: float = 100.0, change_pct: float = 1.0) -> StockQuoteResponse:
    return StockQuoteResponse(ticker=ticker, company_name=ticker, current_price=price, previous_close=price,
                              change=price * change_pct / 100, change_percent=change_pct, as_of="2026-12-08T00:00:00+00:00")


def _history(ticker: str, period: str = "1y") -> StockHistoryResponse:
    closes = 100 * np.cumprod(1 + np.random.default_rng(len(ticker)).normal(0, 0.02, 250))
    pts = [HistoryPoint(timestamp=f"2026-01-01T00:00:{i % 60:02d}", open=c, high=c, low=c, close=c, volume=0)
           for i, c in enumerate(closes)]
    return StockHistoryResponse(ticker=ticker, period=period, data=pts)


def _overview(quoted: set[str]):
    def batch(tickers: list[str]) -> list[StockQuoteResponse]:
        return [_quote(t) for t in tickers if t in quoted]

    treasury = {"source": "US Treasury Daily Par Yield Curve", "curve": [
        {"tenor": "10Y", "yield_pct": 4.4, "change_1m_bps": -5.0}, {"tenor": "2Y", "yield_pct": None}]}
    with (
        patch("app.services.markets_screen.get_batch_quotes", side_effect=batch),
        patch("app.services.markets_screen.get_history", side_effect=_history),
        patch("app.services.markets_screen.fx.snapshot", return_value={"source": "Yahoo Finance", "pairs": []}),
        patch("app.services.intelligence._fetch_us_treasury_curve", return_value=treasury),
        patch("app.services.intelligence._fetch_mas_sora", return_value={"sora_pct": None, "reason": "down"}),
        patch("app.services.intelligence._fetch_bi_rate", return_value={"value_pct": 6.0, "as_of": "2026-11-18",
                                                                        "source": "Bank Indonesia"}),
    ):
        return markets_screen.get_markets_overview()


def test_instruments_without_a_quote_are_left_out_not_faked() -> None:
    ov = _overview({"^GSPC", "VOO", "GC=F", "NVDA", "D05.SI"})
    assert [i.ticker for i in ov.indices] == ["^GSPC"]
    assert [i.ticker for i in ov.etfs] == ["VOO"]
    assert [c.ticker for c in ov.commodities] == ["GC=F"]  # no synthetic coal, nickel or palm oil rows


def test_rates_come_from_their_sources() -> None:
    ov = _overview(set())
    assert [(r.tenor, r.yield_rate, r.change_bps) for r in ov.sovereign_rates] == [("10Y", 4.4, -5.0), ("BI-Rate", 6.0, None)]


def test_unusual_moves_use_volatility_from_history() -> None:
    ov = _overview({"NVDA", "D05.SI"})
    assert {m.ticker for m in ov.unusual_moves} == {"NVDA", "D05.SI"}
    for m in ov.unusual_moves:
        assert 1.0 < m.daily_volatility_1y < 3.0  # about the 2% daily vol of the fake history, not a typed-in figure
        assert m.z_score_shock == pytest.approx(1.0 / m.daily_volatility_1y, abs=0.01)


def test_markets_overview_endpoint():
    with patch("app.services.markets_screen.get_markets_overview", return_value=_overview(set())):
        response = client.get("/api/v1/market/overview")
    assert response.status_code == 200
    data = response.json()
    for key in ("indices", "etfs", "fx_rates", "sovereign_rates", "commodities", "unusual_moves"):
        assert key in data
    assert "public, max-age=" in response.headers.get("Cache-Control", "")
