"""Tests for the live Market Intelligence service and endpoints (Macro, News, Calendar, Models)."""

from datetime import date
from unittest.mock import patch

import pandas as pd

from app.services import intelligence


def test_market_macro_endpoint(client) -> None:
    intelligence._macro_cache.clear()
    mock_treasury = {
        "source": "US Treasury Daily Par Yield Curve",
        "as_of_date": "11/27/2026",
        "curve": [
            {"tenor": "2Y", "yield_pct": 4.69, "yield_1m_ago_pct": 4.55, "change_1m_bps": 14.0},
            {"tenor": "10Y", "yield_pct": 4.92, "yield_1m_ago_pct": 4.80, "change_1m_bps": 12.0},
        ],
        "spread_10y_2y": 0.23,
    }
    mock_mas = {"sora_pct": 3.05, "as_of": "2026-11-27", "source": "MAS Open API"}
    mock_cpi = [{"country": "USA", "label": "US CPI (Annual)", "cpi_pct": 2.9, "period": "2025", "source": "World Bank"}]

    with (
        patch("app.services.intelligence._fetch_us_treasury_curve", return_value=mock_treasury),
        patch("app.services.intelligence._fetch_mas_sora", return_value=mock_mas),
        patch("app.services.intelligence._fetch_world_bank_cpi", return_value=mock_cpi),
        patch("app.services.intelligence._fetch_fed_target_upper", return_value={"value_pct": 3.75, "as_of": "2026-12-01"}),
        patch("app.services.intelligence._fetch_bi_rate", return_value=None),
        patch("app.services.yahoo_finance.get_batch_quotes", return_value=[]),
        patch("app.services.intelligence._fx_rows", return_value=[]),
    ):
        resp = client.get("/api/v1/market/macro")
        assert resp.status_code == 200
        body = resp.json()
        assert body["treasury"]["spread_10y_2y"] == 0.23
        assert body["mas"]["sora_pct"] == 3.05
        assert body["inflation"][0]["country"] == "USA"


def test_market_news_endpoint(client) -> None:
    intelligence._news_cache.clear()
    sample = [
        {
            "title": "NVDA reports strong AI data center demand",
            "link": "https://example.com/nvda",
            "source": "CNBC",
            "published_at": "2026-11-29T10:00:00+00:00",
            "published_display": "29 Nov · 18:00 SGT",
            "tags": ["US", "TECH"],
            "market": "US",
        }
    ]
    with patch("app.services.intelligence._parse_rss_feed", return_value=sample):
        resp = client.get("/api/v1/market/news?lens=TECH")
        assert resp.status_code == 200
        body = resp.json()
        assert body["count"] >= 1
        assert body["articles"][0]["source"] == "CNBC"


def test_market_calendar_endpoint(client) -> None:
    intelligence._calendar_cache.clear()
    sample_events = [
        {
            "date_iso": date(2026, 12, 2).isoformat(),
            "date_label": "WED 02 DEC",
            "days_away": 3,
            "market": "US",
            "type": "DIVIDEND",
            "ticker": "NVDA",
            "event": "NVDA Ex-Dividend Date",
            "status": "CONFIRMED",
            "source": "Yahoo Finance",
        }
    ]
    with patch("app.services.intelligence._fetch_ticker_calendar", return_value=sample_events):
        resp = client.get("/api/v1/market/calendar")
        assert resp.status_code == 200
        body = resp.json()
        assert "quarter_tracker" in body
        assert len(body["events"]) >= 1


def _fx_ok(ccy: str) -> dict:
    rates = {"SGD": 1.3, "IDR": 16000.0, "JPY": 150.0, "EUR": 0.9}
    return {"currency": ccy, "symbol": ccy, "rate": rates[ccy], "previous_close": rates[ccy],
            "as_of": "2026-12-08T00:00:00+00:00", "status": "ok", "reason": None}


def test_market_models_endpoint(client) -> None:
    intelligence._models_cache.clear()
    dates = pd.date_range("2026-01-31", periods=12, freq="ME")
    mock_hist = pd.DataFrame({"Close": [100 + i for i in range(12)]}, index=dates)

    class _MockTicker:
        def history(self, *args, **kwargs):
            return mock_hist

    from app.core.security import require_admin
    from app.main import app

    app.dependency_overrides[require_admin] = lambda: {"id": "admin", "email": "admin@x.test", "role": "admin"}
    try:
        with (
            patch("app.services.intelligence.yf.Ticker", return_value=_MockTicker()),
            patch("app.services.fx._fetch_leg", side_effect=_fx_ok),
        ):
            resp = client.get("/api/v1/market/models?base_currency=USD")
    finally:
        app.dependency_overrides.pop(require_admin, None)
    assert resp.status_code == 200
    body = resp.json()
    assert body["base_currency"] == "USD"
    assert len(body["trend_signals"]) == 5
    assert body["trend_signals"][0]["signal"] == "HOLD"
    assert len(body["stress_tests"]) == 4


def test_fed_target_upper_parses_ny_fed_effr() -> None:
    from unittest.mock import MagicMock

    from app.services import intelligence

    payload = {"refRates": [{"effectiveDate": "2026-12-03", "type": "EFFR", "percentRate": 3.89, "targetRateFrom": 3.75, "targetRateTo": 4.0}]}
    client = MagicMock()
    client.__enter__.return_value.get.return_value = MagicMock(status_code=200, json=lambda: payload)
    with patch("app.services.intelligence.httpx.Client", return_value=client):
        assert intelligence._fetch_fed_target_upper() == {"value_pct": 4.0, "as_of": "2026-12-03"}

    client.__enter__.return_value.get.return_value = MagicMock(status_code=200, json=lambda: {"refRates": []})
    with patch("app.services.intelligence.httpx.Client", return_value=client):
        assert intelligence._fetch_fed_target_upper() is None
