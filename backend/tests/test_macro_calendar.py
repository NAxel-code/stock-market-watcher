"""D2: macro events come from each publisher's schedule, with a source on every event; past events drop out."""

from datetime import date
from unittest.mock import patch

from app.services import intelligence, macro_calendar


def test_every_event_names_its_official_source() -> None:
    for ev in macro_calendar.EVENTS:
        assert ev.source and ev.source_url.startswith("https://"), ev
        assert ev.status in {"CONFIRMED", "EST."}, ev


def test_upcoming_is_scoped_dated_and_drops_past_events() -> None:
    rows = macro_calendar.upcoming(("US",), date(2026, 12, 10))
    assert rows and all(r["market"] == "US" and r["type"] == "MACRO" for r in rows)
    assert all(r["date_iso"] >= "2026-12-10" for r in rows)
    assert "2026-12-09" not in {r["date_iso"] for r in rows}  # the December FOMC has passed
    cpi = next(r for r in rows if r["date_iso"] == "2026-12-10")
    assert cpi["datetime_iso"] == "2026-12-10T08:30:00-05:00" and cpi["days_away"] == 0


def test_2027_fomc_dates_are_estimates_until_confirmed() -> None:
    rows = macro_calendar.upcoming(("US",), date(2027, 1, 1))
    fomc = [r for r in rows if r["event"] == "FOMC rate decision"]
    assert fomc[0]["date_iso"] == "2027-01-27" and all(r["status"] == "EST." for r in fomc)
    assert "2027-10-27" not in {r["date_iso"] for r in fomc}  # strategy-only meeting, no decision


def test_calendar_feed_includes_macro_events_for_the_market() -> None:
    intelligence._calendar_cache.clear()
    bi = macro_calendar.upcoming(("IDX",), date(2026, 12, 8))
    with (
        patch("app.services.intelligence._fetch_ticker_calendar", return_value=[]),
        patch("app.services.macro_calendar.upcoming", return_value=bi) as macro,
    ):
        idx = intelligence.get_live_calendar_events(market="IDX")
    intelligence._calendar_cache.clear()
    assert macro.call_args.args[0] == ("IDX",)
    assert [e["event"] for e in idx["events"] if e["type"] == "MACRO"] == ["Bank Indonesia RDG decision (BI-Rate)"]
