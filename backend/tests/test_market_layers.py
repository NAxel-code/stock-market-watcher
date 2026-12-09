"""Tests for per-market layers: universes, movers, sectors, screener, and market-aware intelligence feeds."""

from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.models.schemas import StockQuoteResponse
from app.services import intelligence, market_layers, market_universe


def _quote(ticker: str, change: float, price: float = 100.0, volume: int = 1_000, from_high: float | None = -10.0,
           cap: float | None = 1e9, sector: str | None = None) -> StockQuoteResponse:
    return StockQuoteResponse(
        ticker=ticker,
        company_name=f"{ticker} Corp",
        current_price=price,
        previous_close=price,
        change=0.0,
        change_percent=change,
        volume=volume,
        market_cap=cap,
        distance_from_52w_high=from_high,
        sector=sector,
        currency="IDR" if ticker.endswith(".JK") else "SGD" if ticker.endswith(".SI") else "USD",
    )


def _fake_batch(tickers: list[str]) -> list[StockQuoteResponse]:
    # Deterministic change per ticker: spread values so ranking is well-defined.
    return [_quote(t, change=float((i % 7) - 3), volume=(i + 1) * 100, from_high=-(i * 3.0)) for i, t in enumerate(tickers)]


def test_parse_market_accepts_known_and_rejects_unknown() -> None:
    assert market_universe.parse_market("idx") == "IDX"
    assert market_universe.parse_market("Global") == "GLOBAL"
    with pytest.raises(HTTPException) as exc:
        market_universe.parse_market("JP")
    assert exc.value.status_code == 400


def test_universes_have_market_suffixes() -> None:
    assert all(t.endswith(".JK") for t in market_universe.tickers_for("IDX"))
    assert all(t.endswith(".SI") for t in market_universe.tickers_for("SGX"))
    assert all("." not in t for t in market_universe.tickers_for("US"))
    glob = market_universe.tickers_for("GLOBAL")
    assert len(glob) == sum(len(market_universe.tickers_for(m)) for m in ("US", "SGX", "IDX"))
    assert len(market_universe.tickers_for("SGX")) >= 10


def test_market_of() -> None:
    assert market_universe.market_of("BBCA.JK") == "IDX"
    assert market_universe.market_of("D05.SI") == "SGX"
    assert market_universe.market_of("NVDA") == "US"
    assert market_universe.market_of("CSPX.L") is None


def test_movers_single_market_sorted_and_scoped() -> None:
    with patch("app.services.market_layers.yf_service.get_batch_quotes", side_effect=_fake_batch):
        res = market_layers.get_movers("IDX")
    assert res.market == "IDX"
    changes = [r.change_percent for r in res.gainers]
    assert changes == sorted(changes, reverse=True)
    assert all(r.change_percent > 0 for r in res.gainers)
    assert all(r.change_percent < 0 for r in res.losers)
    assert all(r.market == "IDX" for r in res.gainers + res.losers + res.most_active)
    volumes = [r.volume or 0 for r in res.most_active]
    assert volumes == sorted(volumes, reverse=True)


def test_movers_global_merges_all_markets() -> None:
    with patch("app.services.market_layers.yf_service.get_batch_quotes", side_effect=_fake_batch):
        res = market_layers.get_movers("GLOBAL", limit=50)
    markets = {r.market for r in res.gainers + res.losers}
    assert markets == {"US", "SGX", "IDX"}


def _usd(frm: str, to: str) -> dict:
    return {"rate": {"USD": 1.0, "SGD": 0.75, "IDR": 0.00006}[frm]}


def test_sectors_weighted_by_market_cap() -> None:
    # B7: BBCA is three times BBRI's size, so the sector moves 3/4 with BBCA.
    quotes = [_quote("BBCA.JK", 2.0, cap=3e15), _quote("BBRI.JK", 4.0, cap=1e15), _quote("TLKM.JK", -1.0)]
    with (
        patch("app.services.market_layers.yf_service.get_batch_quotes", return_value=quotes),
        patch("app.services.market_layers.fx.rate", side_effect=_usd),
    ):
        res = market_layers.get_sectors("IDX")
    fin = next(s for s in res.sectors if s.sector == "Financials")
    assert fin.avg_change_percent == pytest.approx(2.5)
    assert fin.count == 2
    assert fin.best == "BBRI.JK"
    assert fin.by_market == {"IDX": pytest.approx(2.5)}


def test_sector_without_caps_has_no_figure() -> None:
    quotes = [_quote("BBCA.JK", 2.0, cap=None), _quote("BBRI.JK", 4.0, cap=None)]
    with (
        patch("app.services.market_layers.yf_service.get_batch_quotes", return_value=quotes),
        patch("app.services.market_layers.fx.rate", side_effect=_usd),
    ):
        res = market_layers.get_sectors("IDX")
    fin = next(s for s in res.sectors if s.sector == "Financials")
    assert fin.avg_change_percent is None and fin.by_market == {}


def test_screener_filters() -> None:
    quotes = [
        _quote("NVDA", 3.0, from_high=-31.5),
        _quote("MSFT", 1.0, from_high=-10.6),
        _quote("TSLA", -2.0, from_high=-25.0),
    ]
    with patch("app.services.market_layers.yf_service.get_batch_quotes", return_value=quotes):
        res = market_layers.get_screener("US", max_from_high=-20.0)
        assert [r.ticker for r in res.rows] == ["NVDA", "TSLA"]
        assert res.universe_size == len(market_universe.tickers_for("US"))

        res = market_layers.get_screener("US", max_from_high=-20.0, min_change=0.0)
        assert [r.ticker for r in res.rows] == ["NVDA"]

        res = market_layers.get_screener("US", sector="Technology")
        assert {r.ticker for r in res.rows} == {"NVDA", "MSFT"}


def test_movers_endpoint_rejects_unknown_market(client) -> None:
    assert client.get("/api/v1/market/movers?market=JP").status_code == 400


def test_movers_endpoint(client) -> None:
    with patch("app.services.market_layers.yf_service.get_batch_quotes", side_effect=_fake_batch):
        resp = client.get("/api/v1/market/movers?market=sgx")
    assert resp.status_code == 200
    assert resp.json()["market"] == "SGX"


def test_news_market_scoping() -> None:
    intelligence._news_cache.clear()

    def fake_parse(url: str, source: str, tag: str, market: str):
        return [{
            "title": f"{market} headline from {source}",
            "link": "https://example.com",
            "source": source,
            "published_at": "2026-12-01T00:00:00+00:00",
            "published_display": "01 Dec",
            "tags": [tag],
            "market": market,
        }]

    with patch("app.services.intelligence._parse_rss_feed", side_effect=fake_parse):
        idx = intelligence.get_live_news_feed(market="IDX")
        glob = intelligence.get_live_news_feed(market="GLOBAL")
    assert idx["market"] == "IDX"
    assert {a["market"] for a in idx["articles"]} == {"IDX"}
    assert {a["market"] for a in glob["articles"]} == {"US", "SGX", "IDX"}


def test_calendar_market_scoping() -> None:
    intelligence._calendar_cache.clear()
    seen: list[str] = []

    def fake_cal(sym: str, market: str):
        seen.append(sym)
        return []

    with patch("app.services.intelligence._fetch_ticker_calendar", side_effect=fake_cal):
        intelligence.get_live_calendar_events(market="SGX")
    assert seen and all(s.endswith(".SI") for s in seen)


def test_macro_market_scoping() -> None:
    intelligence._macro_cache.clear()
    cpi = [
        {"country": "USA", "label": "US CPI", "cpi_pct": 2.9, "period": "2025", "source": "World Bank"},
        {"country": "IDN", "label": "Indonesia CPI", "cpi_pct": 2.3, "period": "2025", "source": "World Bank"},
    ]
    with (
        patch("app.services.intelligence._fetch_us_treasury_curve", return_value={"curve": []}),
        patch("app.services.intelligence._fetch_mas_sora", return_value={"sora_pct": 3.0}),
        patch("app.services.intelligence._fetch_world_bank_cpi", return_value=cpi),
        patch("app.services.intelligence._fetch_fed_target_upper", return_value=None),
        patch("app.services.intelligence._fetch_bi_rate", return_value=None),
        patch("app.services.yahoo_finance.get_batch_quotes", return_value=[]),
        patch("app.services.intelligence._fx_rows", return_value=[]),
    ):
        idx = intelligence.get_live_macro_data(market="IDX")
        glob = intelligence.get_live_macro_data(market="GLOBAL")
    assert idx["treasury"] is None and idx["mas"] is None
    assert [c["country"] for c in idx["inflation"]] == ["IDN"]
    assert [b["market"] for b in idx["central_banks"]] == ["IDX"]
    bi = idx["central_banks"][0]
    assert bi["status"] == "not_connected" and bi["value_pct"] is None
    assert [b["market"] for b in glob["central_banks"]] == ["US", "SGX", "IDX"]


def _fx_ok(ccy: str) -> dict:
    rates = {"SGD": 1.3, "IDR": 16000.0, "JPY": 150.0, "EUR": 0.9}
    return {"currency": ccy, "symbol": ccy, "rate": rates[ccy], "previous_close": rates[ccy],
            "as_of": "2026-12-08T00:00:00+00:00", "status": "ok", "reason": None}


def test_models_market_scoping() -> None:
    intelligence._models_cache.clear()
    with (
        patch("app.services.intelligence.yf.Ticker", side_effect=Exception("offline")),
        patch("app.services.fx._fetch_leg", side_effect=_fx_ok),
    ):
        res = intelligence.get_live_models_overview(base_currency="USD", market="IDX")
    assert res["market"] == "IDX"
    assert {s["ticker"] for s in res["trend_signals"]} == {"^JKSE", "^JKLQ45", "EIDO"}
    assert all(s["signal"] == "UNAVAILABLE" for s in res["trend_signals"])
    assert [t["market"] for t in res["stress_tests"]] == ["IDX"]
    # B10: the IDX tab works on the IDX slice of the portfolio (BBCA alone), not on the whole portfolio.
    assert res["concentration"]["top3_tickers"] == ["BBCA.JK"] and res["concentration"]["largest_pct"] == 100.0
    assert res["concentration"]["by_currency"] == {"IDR": 100.0}
    assert res["stress_tests"][0]["portfolio_pct"] == -15.0


def test_models_global_uses_the_whole_portfolio() -> None:
    intelligence._models_cache.clear()
    with (
        patch("app.services.intelligence.yf.Ticker", side_effect=Exception("offline")),
        patch("app.services.fx._fetch_leg", side_effect=_fx_ok),
    ):
        res = intelligence.get_live_models_overview(base_currency="USD", market="GLOBAL")
    assert len(res["concentration"]["top3_tickers"]) == 3
    assert {"US", "SGX", "IDX"} <= {t["market"] for t in res["stress_tests"]}


def test_models_without_fx_keeps_trend_signals_and_marks_portfolio_not_connected() -> None:
    intelligence._models_cache.clear()
    with patch("app.services.intelligence.yf.Ticker", side_effect=Exception("offline")):
        res = intelligence.get_live_models_overview(base_currency="USD", market="IDX")
    assert res["trend_signals"]
    assert res["portfolio_status"]["status"] == "not_connected"
    assert res["concentration"] is None and res["stress_tests"] == [] and res["total_value_base"] is None


def test_singapore_news_has_more_than_one_source() -> None:
    """D7: Singapore had a single Google News query; it now has Singapore newsrooms too."""
    sources = {src for _url, src, _tag in intelligence._NEWS_FEEDS["SGX"]}
    assert {"The Business Times", "The Straits Times", "CNA"} <= sources
