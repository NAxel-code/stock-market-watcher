"""D5: one instrument registry — ticker, market, listing currency, type, lot size, tick rule, sector."""

import pytest
from fastapi.testclient import TestClient

from app.services import market_universe, registry, security_master

STOCK_CURRENCY = {"US": "USD", "SGX": "SGD", "IDX": "IDR"}
# Listings quoted in another currency than their market's; the registry, not the suffix, says so.
USD_ON_SGX = {"H78.SI", "J36.SI", "D01.SI"}


def test_covers_the_46_names_the_etfs_held_and_london_listings() -> None:
    stocks = [i for i in registry.all_instruments() if i.type == "stock"]
    by_market = {m: [i for i in stocks if i.market == m] for m in ("US", "SGX", "IDX")}
    assert sum(len(v) for v in by_market.values()) >= 46
    for ticker in ("ES3.SI", "VWRA.L", "CSPX.L"):
        assert registry.get(ticker).type == "etf"
    vwra = registry.get("vwra.l")
    assert (vwra.market, vwra.currency) == ("LSE", "USD")


def test_stocks_list_in_their_market_currency_and_board_lot() -> None:
    for inst in registry.all_instruments():
        if inst.type != "stock":
            continue
        expected = "USD" if inst.ticker in USD_ON_SGX else STOCK_CURRENCY[inst.market]
        assert inst.currency == expected, inst.ticker
        assert inst.lot_size == (1 if inst.market == "US" else 100), inst.ticker
        assert inst.sector, inst.ticker


@pytest.mark.parametrize(
    "ticker,price,tick",
    [
        ("D05.SI", 38.2, 0.01),
        ("D05.SI", 0.5, 0.005),
        ("D05.SI", 0.15, 0.001),
        ("BBCA.JK", 7850, 25),
        ("GOTO.JK", 60, 1),
        ("AAPL", 200.0, None),  # amended Rule 612: $0.01 or $0.005 by spread tier; not guessed
        ("AAPL", 0.5, 0.0001),
        ("ES3.SI", 4.0, None),  # SGX sets ETF ticks per product
        ("VWRA.L", 140.0, None),
        ("^STI", 4000.0, None),
    ],
)
def test_tick_size_follows_the_registry_rule(ticker: str, price: float, tick: float | None) -> None:
    assert registry.tick_size(ticker, price) == tick


def test_unknown_ticker_is_not_guessed() -> None:
    assert registry.get("NOPE.XX") is None
    assert registry.tick_size("NOPE.XX", 10.0) is None


def test_universe_and_security_master_read_from_the_registry() -> None:
    for market in ("US", "SGX", "IDX"):
        expected = [i.ticker for i in registry.all_instruments() if i.type == "stock" and i.market == market]
        assert market_universe.tickers_for(market) == expected
    aapl = security_master.get_security("AAPL")
    assert aapl.isin == "US0378331005"
    assert aapl.sector == registry.get("AAPL").sector


def test_instruments_endpoints(client: TestClient) -> None:
    res = client.get("/api/v1/instruments")
    assert res.status_code == 200
    assert res.json()["total"] == len(registry.all_instruments())

    sgx = client.get("/api/v1/instruments", params={"market": "sgx", "type": "stock"}).json()
    assert sgx["instruments"] and all(i["market"] == "SGX" and i["type"] == "stock" for i in sgx["instruments"])

    one = client.get("/api/v1/instruments/VWRA.L")
    assert one.status_code == 200
    assert one.json()["tick_rule"] is None or isinstance(one.json()["tick_rule"], str)
    assert client.get("/api/v1/instruments/NOPE.XX").status_code == 404


def test_singapore_universe_covers_the_sti_names() -> None:
    sgx = [i.ticker for i in registry.all_instruments() if i.type == "stock" and i.market == "SGX"]
    assert len(sgx) == 30 and len(set(sgx)) == 30
