"""Stage 2 quote fixes: B1 (7-day change from history) and B2 (tick size from the registry's tick rule)."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from app.services import yahoo_finance as yf_service


@pytest.fixture(autouse=True)
def _clear():
    yf_service._quote_cache.clear()
    yf_service._sparkline_cache.clear()
    yield
    yf_service._quote_cache.clear()
    yf_service._sparkline_cache.clear()


def _daily(closes: list[float], end: str = "2026-12-08") -> pd.DataFrame:
    idx = pd.bdate_range(end=end, periods=len(closes), tz="Asia/Singapore")
    return pd.DataFrame({"Close": closes}, index=idx)


def _ticker(price: float, prev: float, daily: pd.DataFrame) -> MagicMock:
    t = MagicMock()
    t.fast_info = SimpleNamespace(last_price=price, previous_close=prev, day_high=None, day_low=None,
                                  year_high=None, year_low=None, market_cap=None, last_volume=None, currency="SGD")

    def history(period: str = "1d", interval: str = "1d", **_kw):
        return daily if interval == "1d" else pd.DataFrame()

    t.history.side_effect = history
    return t


def test_seven_day_change_comes_from_daily_closes_not_yesterday() -> None:
    # Fri 27 Nov .. Tue 8 Dec: the close on 1 Dec (7 days before the last bar) is the base.
    daily = _daily([30.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0])
    with patch("yfinance.Ticker", return_value=_ticker(38.2, 38.0, daily)):
        q = yf_service.get_quote("D05.SI")
    assert q.sparkline_7d == [33.0, 34.0, 35.0, 36.0, 37.0, 38.2]
    assert q.change_7d_percent == pytest.approx((38.2 - 33.0) / 33.0 * 100, abs=0.01)
    assert q.change_7d_percent != pytest.approx(q.change_percent, abs=0.01)


def test_no_history_means_no_seven_day_figure() -> None:
    with patch("yfinance.Ticker", return_value=_ticker(38.2, 38.0, pd.DataFrame())):
        q = yf_service.get_quote("D05.SI")
    assert q.sparkline_7d == [] and q.change_7d_percent is None


@pytest.mark.parametrize("ticker,price,tick", [("D05.SI", 38.2, 0.01), ("D05.SI", 0.5, 0.005), ("AAPL", 200.0, None)])
def test_tick_size_comes_from_the_registry_rule(ticker: str, price: float, tick: float | None) -> None:
    with patch("yfinance.Ticker", return_value=_ticker(price, price, pd.DataFrame())):
        q = yf_service.get_quote(ticker)
    assert q.tick_size == tick
