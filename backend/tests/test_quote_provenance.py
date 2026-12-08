"""D6: every quote carries its source, as-of time and feed type (live, delayed, close)."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from app.services import yahoo_finance as yf_service
from app.services.providers.finnhub import FinnhubProvider


@pytest.mark.parametrize(
    "ticker,now_utc,feed,delay",
    [
        ("AAPL", "2026-12-08T15:00:00", "live", 0),  # 10:00 New York, in session
        ("AAPL", "2026-12-08T22:00:00", "close", 0),  # 17:00 New York
        ("D05.SI", "2026-12-08T02:00:00", "delayed", 10),  # 10:00 Singapore
        ("D05.SI", "2026-12-08T04:30:00", "close", 10),  # 12:30 Singapore, mid-day break
        ("BBCA.JK", "2026-12-08T03:00:00", "delayed", 10),  # 10:00 Jakarta
        ("VWRA.L", "2026-12-08T10:00:00", "delayed", 15),  # 10:00 London
        ("D05.SI", "2027-02-08T02:00:00", "close", 10),  # SGX holiday
    ],
)
def test_feed_type_follows_the_market_session(ticker: str, now_utc: str, feed: str, delay: int) -> None:
    now = datetime.fromisoformat(now_utc).replace(tzinfo=UTC)
    assert yf_service.feed_type(ticker, now) == (feed, delay)


def test_quote_carries_source_time_and_feed() -> None:
    yf_service._quote_cache.clear()
    bar_time = pd.Timestamp("2026-12-08 09:58:00", tz="Asia/Singapore")
    ticker = MagicMock()
    ticker.fast_info = SimpleNamespace(
        last_price=38.2, previous_close=38.0, day_high=None, day_low=None, year_high=None,
        year_low=None, market_cap=None, last_volume=None, currency="SGD",
    )
    ticker.history.return_value = pd.DataFrame({"Close": [38.2]}, index=pd.DatetimeIndex([bar_time]))
    with (
        patch("yfinance.Ticker", return_value=ticker),
        patch.object(yf_service, "feed_type", return_value=("delayed", 10)),
    ):
        q = yf_service.get_quote("D05.SI")
    assert q.source == "Yahoo Finance"
    assert q.as_of == "2026-12-08T01:58:00+00:00"
    assert (q.feed_type, q.delay_minutes) == ("delayed", 10)


def test_finnhub_only_answers_for_us_listings() -> None:
    provider = FinnhubProvider()
    provider.api_key = "test-key"
    assert provider.get_quote("D05.SI") is None
    assert provider.get_quote("VWRA.L") is None
