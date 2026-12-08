"""B3: calendar events are EST. until a source confirms them, past events drop out, times are ISO."""

from datetime import date, datetime, timedelta
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from app.services import intelligence

TODAY = datetime.now(ZoneInfo("Asia/Singapore")).date()


def _cal(earnings: list[date], ex_div: date | None) -> MagicMock:
    t = MagicMock()
    t.calendar = {"Earnings Date": earnings, "Ex-Dividend Date": ex_div}
    return t


def test_yahoo_dates_are_estimates() -> None:
    with patch("app.services.intelligence.yf.Ticker", return_value=_cal([TODAY + timedelta(days=20)], TODAY + timedelta(days=5))):
        events = intelligence._fetch_ticker_calendar("D05.SI", "SGX")
    assert [e["type"] for e in events] == ["EARNINGS", "DIVIDEND"]
    assert all(e["status"] == "EST." for e in events)


def test_past_events_are_dropped() -> None:
    with patch("app.services.intelligence.yf.Ticker", return_value=_cal([TODAY - timedelta(days=2)], TODAY - timedelta(days=1))):
        assert intelligence._fetch_ticker_calendar("D05.SI", "SGX") == []


def test_feed_time_is_iso() -> None:
    intelligence._calendar_cache.clear()
    with patch("app.services.intelligence._fetch_ticker_calendar", return_value=[]):
        data = intelligence.get_live_calendar_events(market="US")
    intelligence._calendar_cache.clear()
    assert datetime.fromisoformat(data["as_of"]).tzinfo is not None
