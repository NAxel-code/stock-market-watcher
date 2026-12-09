"""Stage 4 page 5 (Macro): FX from the FX service, honest Treasury dates, commodities from the API, and a schema."""

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from app.models.schemas import StockQuoteResponse
from app.services import fx, intelligence


def _leg(ccy: str, fail: set[str] = frozenset()) -> dict:
    rates = {"SGD": 1.3, "IDR": 16000.0, "JPY": 150.0, "EUR": 0.9}
    if ccy in fail:
        return {"currency": ccy, "symbol": ccy, "rate": None, "previous_close": None, "as_of": None,
                "status": "not_connected", "reason": f"Yahoo sent no {ccy} quote"}
    return {"currency": ccy, "symbol": ccy, "rate": rates[ccy], "previous_close": rates[ccy] * 0.99,
            "as_of": "2026-12-08T08:00:00+00:00", "status": "ok", "reason": None}


def _quote(ticker: str, price: float) -> StockQuoteResponse:
    return StockQuoteResponse(ticker=ticker, company_name=ticker, current_price=price, previous_close=price - 1,
                              change=1.0, change_percent=1.5, source="Yahoo Finance", as_of="2026-12-08T08:00:00+00:00")


def _macro(market: str, fail: set[str] = frozenset(), quotes=None, treasury=None, fed=None):
    intelligence._macro_cache.clear()
    fx._snapshot_cache.clear()
    with (
        patch("app.services.fx._fetch_leg", side_effect=lambda c: _leg(c, fail)),
        patch("app.services.intelligence._fetch_us_treasury_curve", return_value=treasury),
        patch("app.services.intelligence._fetch_mas_sora", return_value={"sora_pct": 3.0, "as_of": "2026-12-05",
                                                                         "source": "MAS Open API", "reason": None}),
        patch("app.services.intelligence._fetch_world_bank_cpi", return_value=[]),
        patch("app.services.intelligence._fetch_fed_target_upper", return_value=fed),
        patch("app.services.intelligence._fetch_bi_rate", return_value=None),
        patch("app.services.yahoo_finance.get_batch_quotes", return_value=quotes or []),
    ):
        data = intelligence.get_live_macro_data(market=market)
    intelligence._macro_cache.clear()
    fx._snapshot_cache.clear()
    return data


@pytest.mark.parametrize(
    ("market", "pairs"),
    [("GLOBAL", ["USD/SGD", "USD/IDR", "SGD/IDR", "USD/JPY"]), ("US", ["EUR/USD", "USD/JPY"]),
     ("SGX", ["USD/SGD", "SGD/IDR"]), ("IDX", ["USD/IDR", "SGD/IDR"])],
)
def test_fx_comes_from_the_fx_service(market: str, pairs: list[str]) -> None:
    rows = _macro(market)["fx"]
    assert [r["pair"] for r in rows] == pairs
    assert all(r["source"] == "Yahoo Finance" and r["as_of"] and r["status"] == "ok" for r in rows)
    sgd_idr = next((r for r in rows if r["pair"] == "SGD/IDR"), None)
    if sgd_idr:
        assert sgd_idr["rate"] == pytest.approx(16000.0 / 1.3)


def test_an_fx_pair_without_a_leg_is_not_connected_with_the_reason() -> None:
    rows = {r["pair"]: r for r in _macro("IDX", fail={"IDR"})["fx"]}
    assert rows["USD/IDR"]["status"] == "not_connected" and rows["USD/IDR"]["rate"] is None
    assert "IDR" in rows["USD/IDR"]["reason"]


def test_commodities_come_from_the_api_on_global_only() -> None:
    rows = _macro("GLOBAL", quotes=[_quote("BZ=F", 74.1), _quote("GC=F", 2650.0)])["commodities"]
    by = {r["ticker"]: r for r in rows}
    assert list(by) == ["BZ=F", "CL=F", "GC=F", "HG=F"]
    assert by["BZ=F"]["price"] == 74.1 and by["BZ=F"]["unit"] == "$/bbl" and by["BZ=F"]["status"] == "ok"
    assert by["BZ=F"]["name"] == "Brent crude" and by["BZ=F"]["name_id"] == "Minyak Brent"
    assert by["CL=F"]["status"] == "not_connected" and by["CL=F"]["price"] is None and by["CL=F"]["reason"]
    assert _macro("SGX")["commodities"] == []


def test_fed_row_says_why_it_is_not_connected() -> None:
    fed = next(b for b in _macro("US")["central_banks"] if b["market"] == "US")
    assert fed["status"] == "not_connected" and fed["reason"]


def test_treasury_fallback_dates_its_own_data_and_compares_a_month_back() -> None:
    days = pd.bdate_range("2026-10-01", "2026-12-04")
    hist = pd.DataFrame({"Close": [4.0 + i * 0.01 for i in range(len(days))]}, index=days)
    failing = MagicMock()
    failing.__enter__.return_value.get.side_effect = RuntimeError("down")
    with (
        patch("app.services.intelligence.httpx.Client", return_value=failing),
        patch("app.services.intelligence.yf.Ticker") as tk,
    ):
        tk.return_value.history.return_value = hist
        res = intelligence._fetch_us_treasury_curve()
    assert res["as_of_date"] == "2026-12-04"
    ten = next(p for p in res["curve"] if p["tenor"] == "10Y")
    assert ten["yield_1m_ago_pct"] == round(float(hist["Close"].iloc[-22]), 2)
    assert ten["change_1m_bps"] == pytest.approx(21.0)


def test_endpoint_matches_its_schema(client) -> None:
    intelligence._macro_cache.clear()
    fx._snapshot_cache.clear()
    with (
        patch("app.services.fx._fetch_leg", side_effect=_leg),
        patch("app.services.intelligence._fetch_us_treasury_curve", return_value=None),
        patch("app.services.intelligence._fetch_mas_sora", return_value={"sora_pct": None, "as_of": None,
                                                                         "source": "MAS Open API", "reason": "down"}),
        patch("app.services.intelligence._fetch_world_bank_cpi", return_value=[]),
        patch("app.services.intelligence._fetch_fed_target_upper", return_value=None),
        patch("app.services.intelligence._fetch_bi_rate", return_value=None),
        patch("app.services.yahoo_finance.get_batch_quotes", return_value=[]),
    ):
        res = client.get("/api/v1/market/macro?market=GLOBAL")
    intelligence._macro_cache.clear()
    fx._snapshot_cache.clear()
    assert res.status_code == 200
    schema = client.get("/openapi.json").json()["paths"]["/api/v1/market/macro"]["get"]["responses"]["200"]
    assert schema["content"]["application/json"]["schema"]["$ref"].endswith("MacroResponse")
