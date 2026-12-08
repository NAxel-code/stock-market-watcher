"""Stage 4 page 5 (Calendar): every event names its source, exchange holidays are listed, and the feed has a schema."""

from datetime import date
from unittest.mock import patch

from app.services import intelligence, market_profiles


def _feed(market: str, today: date = date(2026, 12, 8), fetch=None):
    intelligence._calendar_cache.clear()
    with (
        patch("app.services.intelligence._fetch_ticker_calendar", side_effect=fetch or (lambda sym, mkt: [])),
        patch("app.services.intelligence._today_sgt", return_value=today),
    ):
        data = intelligence.get_live_calendar_events(market=market)
    intelligence._calendar_cache.clear()
    return data


def test_exchange_holidays_are_on_the_calendar_with_their_source() -> None:
    events = _feed("SGX")["events"]
    hols = [e for e in events if e["type"] == "HOLIDAY"]
    expected = [h for h in market_profiles.holidays("SGX") if h["date"] >= "2026-12-08"]
    assert [e["date_iso"] for e in hols] == [h["date"] for h in expected]
    ny = next(e for e in hols if e["date_iso"] == "2027-01-01")
    assert ny["market"] == "SGX" and ny["status"] == "CONFIRMED" and ny["ticker"] is None
    assert ny["event"] == "SGX closed: New Year's Day"
    assert ny["source"].startswith("MOM") and ny["source_url"].startswith("https://www.mom.gov.sg/")
    assert all(e["source"] for e in hols)
    assert {e["market"] for e in hols} == {"SGX"}


def test_past_holidays_are_left_out() -> None:
    hols = [e for e in _feed("US", today=date(2027, 7, 1))["events"] if e["type"] == "HOLIDAY"]
    assert hols and all(e["date_iso"] >= "2027-07-01" for e in hols)


def test_yahoo_events_name_their_source_and_take_the_market_of_the_list() -> None:
    seen: list[tuple[str, str]] = []

    def fetch(sym: str, market: str):
        seen.append((sym, market))
        return []

    _feed("GLOBAL", fetch=fetch)
    assert {m for _, m in seen} == {"US", "SGX", "IDX"}
    assert all((m == "SGX") == s.endswith(".SI") for s, m in seen)


def test_yahoo_event_shape() -> None:
    cal = {"Earnings Date": [date(2027, 1, 28)], "Ex-Dividend Date": date(2026, 12, 11)}
    with (
        patch("app.services.intelligence.yf.Ticker") as tk,
        patch("app.services.intelligence._today_sgt", return_value=date(2026, 12, 8)),
    ):
        tk.return_value.calendar = cal
        rows = intelligence._fetch_ticker_calendar("D05.SI", "SGX")
    assert {r["type"] for r in rows} == {"EARNINGS", "DIVIDEND"}
    assert all(r["source"] == "Yahoo Finance" and r["market"] == "SGX" and r["status"] == "EST." for r in rows)


def test_endpoint_matches_its_schema(client) -> None:
    intelligence._calendar_cache.clear()
    with patch("app.services.intelligence._fetch_ticker_calendar", return_value=[]):
        res = client.get("/api/v1/market/calendar?market=IDX")
    intelligence._calendar_cache.clear()
    assert res.status_code == 200
    body = res.json()
    assert body["market"] == "IDX"
    assert body["events"] and all(e["source"] for e in body["events"])
    assert set(body["quarter_tracker"]) == {"quarter_label", "day_of_quarter", "total_days", "days_left", "progress_pct"}
    assert "/api/v1/market/calendar" in client.get("/openapi.json").json()["paths"]
    schema = client.get("/openapi.json").json()["paths"]["/api/v1/market/calendar"]["get"]["responses"]["200"]
    assert schema["content"]["application/json"]["schema"]["$ref"].endswith("CalendarEventsResponse")
