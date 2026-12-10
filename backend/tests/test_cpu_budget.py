"""CPU budget: Vercel counts every CPU second, so work that gives the same answer is done once (CPU1, CPU3)."""

import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import httpx
import pytest

from app.models.schemas import StockQuoteResponse
from app.services import company_data, intelligence, market_layers
from app.services import yahoo_finance as yf_service
from app.services.providers.finnhub import FinnhubProvider


@pytest.fixture
def tls_contexts(monkeypatch) -> list:
    """The `verify` value of every outgoing call; the network itself is refused."""
    seen: list = []

    def refuse(*_args, verify=True, **_kwargs):
        seen.append(verify)
        raise httpx.ConnectError("no network in tests")

    monkeypatch.setattr(httpx, "Client", refuse)
    monkeypatch.setattr(httpx, "get", refuse)
    return seen


def test_every_outgoing_call_shares_one_tls_context(tls_contexts, monkeypatch) -> None:
    """CPU1: a new context parses the whole CA bundle (0.7 s of CPU); news opened one per feed, 15 s in all."""
    monkeypatch.setattr(company_data.settings, "sec_user_agent", "TetraHedge test")
    company_data._cik_cache.clear()
    company_data._filings_cache.clear()

    intelligence._fetch_us_treasury_curve()
    intelligence._fetch_mas_sora_live()
    intelligence._fetch_bi_rate()
    intelligence._fetch_world_bank_cpi()
    intelligence._fetch_fed_target_upper()
    with pytest.raises(httpx.ConnectError):
        intelligence._parse_rss_feed("https://example.test/rss", "Example", "US")
    FinnhubProvider(api_key="test").get_quote("AAPL")
    company_data.filings("AAPL")  # CIK known: the submissions call
    with pytest.raises(httpx.ConnectError):
        company_data._cik_for("ZZZZ")  # CIK unknown: the ticker-list call

    assert len(tls_contexts) == 9
    assert all(isinstance(v, ssl.SSLContext) for v in tls_contexts), tls_contexts
    assert len({id(v) for v in tls_contexts}) == 1
    assert tls_contexts[0].verify_mode == ssl.CERT_REQUIRED and tls_contexts[0].check_hostname


# CPU3: how long a quote is kept follows the listing's own session.

def _lifetime(ticker: str, now_utc: str) -> float:
    return yf_service.quote_lifetime_s(ticker, datetime.fromisoformat(now_utc))


@pytest.mark.parametrize("ticker, now_utc", [
    ("AAPL", "2026-12-09T15:00:00+00:00"),  # 10:00 in New York
    ("D05.SI", "2026-12-09T02:00:00+00:00"),  # 10:00 in Singapore
    ("BBCA.JK", "2026-12-09T03:00:00+00:00"),  # 10:00 in Jakarta
])
def test_a_quote_lives_two_minutes_while_its_market_trades(ticker: str, now_utc: str) -> None:
    assert _lifetime(ticker, now_utc) == 120


@pytest.mark.parametrize("ticker, now_utc", [
    ("AAPL", "2026-12-09T03:00:00+00:00"),  # 22:00 in New York
    ("D05.SI", "2026-12-09T15:00:00+00:00"),  # 23:00 in Singapore
    ("BBCA.JK", "2026-12-12T03:00:00+00:00"),  # Saturday in Jakarta
    ("AAPL", "2026-12-25T15:00:00+00:00"),  # Christmas Day
])
def test_a_quote_lives_fifteen_minutes_while_its_market_is_closed(ticker: str, now_utc: str) -> None:
    assert _lifetime(ticker, now_utc) == 900


@pytest.mark.parametrize("now_utc", [
    "2026-12-09T14:20:00+00:00",  # 10 minutes before New York opens
    "2026-12-09T21:10:00+00:00",  # 10 minutes after it closes: the closing price may not be in yet
])
def test_a_quote_kept_around_the_open_or_close_stays_short(now_utc: str) -> None:
    assert _lifetime("AAPL", now_utc) == 120


@pytest.mark.parametrize("symbol", ["USDSGD=X", "GC=F", "BTC-USD"])
def test_symbols_that_trade_outside_exchange_hours_stay_short(symbol: str) -> None:
    assert _lifetime(symbol, "2026-12-09T03:00:00+00:00") == 120


def test_the_quote_cache_applies_that_lifetime(monkeypatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr(yf_service, "quote_lifetime_s", lambda t, now=None: 900 if t == "CLOSED" else 120)
    cache = yf_service._new_quote_cache(timer=lambda: clock[0])
    cache["OPEN"] = cache["CLOSED"] = {}
    clock[0] += 121
    assert "OPEN" not in cache and "CLOSED" in cache
    clock[0] += 780
    assert "CLOSED" not in cache


# CPU3: Movers, Sectors and the screener read the same rows.

def _rows_batch(tickers: list[str]) -> list[StockQuoteResponse]:
    return [StockQuoteResponse(ticker=t, company_name=t, current_price=10.0, previous_close=9.0, change=1.0,
                               change_percent=1.0, currency="USD") for t in tickers]


def test_movers_sectors_and_screener_share_one_fetch(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(yf_service, "get_batch_quotes", lambda ts: calls.append(1) or _rows_batch(ts))
    movers = market_layers.get_movers("US")
    sectors = market_layers.get_sectors("US")
    screener = market_layers.get_screener("US")
    assert len(calls) == 1
    assert movers.as_of == sectors.as_of == screener.as_of  # the fetch time, not the time of asking
    market_layers.get_movers("IDX")
    assert len(calls) == 2  # another market is another fetch


def test_two_requests_at_once_make_one_fetch(monkeypatch) -> None:
    calls = []

    def slow(tickers):
        calls.append(1)
        time.sleep(0.2)
        return _rows_batch(tickers)

    monkeypatch.setattr(yf_service, "get_batch_quotes", slow)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(market_layers.get_movers, ["US", "US"]))
    assert len(calls) == 1


def test_a_fetch_that_mostly_failed_is_not_kept(monkeypatch) -> None:
    monkeypatch.setattr(yf_service, "get_batch_quotes", lambda ts: _rows_batch(ts[:2]))
    assert len(market_layers.get_screener("US").rows) == 2
    monkeypatch.setattr(yf_service, "get_batch_quotes", _rows_batch)
    assert len(market_layers.get_screener("US").rows) == len(market_layers.items_for("US"))
