"""Macro event calendar (D2): central-bank decisions and statistics releases, each with its official source.

Dates are entered by hand from each publisher's own schedule page (read 8 Dec 2026), because none of them offers
an API. Status follows the publisher: CONFIRMED when the schedule is final, EST. when it calls the date tentative
or only gives a deadline. Add the next year's dates when the publisher announces them; nothing is extrapolated.

Sources
- Federal Reserve, FOMC calendar (revised 12 Nov 2026): 2027 dates are tentative until confirmed at the meeting
  before. The 26-27 Oct 2027 meeting is strategy-only (no rate decision) and is left out.
- US Bureau of Labor Statistics, release schedules for CPI and the Employment Situation (08:30 ET).
- MAS Advance Release Calendar: January 2027 Monetary Policy Statement "no later than 29 Jan 2027".
- Bank Indonesia, 2026 RDG schedule (press release 27/308/DKom, 22 Dec 2025); the 2027 schedule is not out yet.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

FED_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
BLS_CPI_URL = "https://www.bls.gov/schedule/news_release/cpi.htm"
BLS_EMP_URL = "https://www.bls.gov/schedule/news_release/empsit.htm"
MAS_URL = "https://www.mas.gov.sg/monetary-policy/advance-release-calendar"
BI_URL = "https://www.bi.go.id/id/publikasi/ruang-media/news-release/Pages/sp_2730825.aspx"

_ET = "America/New_York"


@dataclass(frozen=True)
class MacroEvent:
    day: date
    market: str
    event: str
    status: str  # "CONFIRMED" | "EST."
    source: str
    source_url: str
    local_time: time | None = None
    tz: str | None = None


def _fomc(d: str, status: str) -> MacroEvent:
    return MacroEvent(date.fromisoformat(d), "US", "FOMC rate decision", status, "Federal Reserve", FED_URL,
                      time(14, 0), _ET)


def _bls(d: str, name: str, url: str) -> MacroEvent:
    return MacroEvent(date.fromisoformat(d), "US", name, "CONFIRMED", "US Bureau of Labor Statistics", url,
                      time(8, 30), _ET)


EVENTS: list[MacroEvent] = [
    _fomc("2026-12-09", "CONFIRMED"),
    *(_fomc(d, "EST.") for d in ("2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28",
                                 "2027-09-15", "2027-11-17")),
    *(_bls(d, f"US CPI ({ref})", BLS_CPI_URL) for d, ref in (
        ("2026-12-10", "Nov 2026"), ("2027-01-13", "Dec 2026"), ("2027-02-11", "Jan 2027"),
        ("2027-03-10", "Feb 2027"), ("2027-04-13", "Mar 2027"), ("2027-05-12", "Apr 2027"),
        ("2027-06-10", "May 2027"))),
    *(_bls(d, f"US Employment Situation ({ref})", BLS_EMP_URL) for d, ref in (
        ("2027-01-08", "Dec 2026"), ("2027-02-05", "Jan 2027"), ("2027-03-05", "Feb 2027"),
        ("2027-04-02", "Mar 2027"), ("2027-05-07", "Apr 2027"), ("2027-06-04", "May 2027"))),
    MacroEvent(date(2027, 1, 29), "SGX", "MAS Monetary Policy Statement (no later than)", "EST.", "MAS", MAS_URL),
    MacroEvent(date(2026, 12, 16), "IDX", "Bank Indonesia RDG decision (BI-Rate)", "CONFIRMED", "Bank Indonesia",
               BI_URL),
]


def upcoming(markets: tuple[str, ...], today: date) -> list[dict]:
    """Events on or after `today` for the given markets, in the calendar's event shape."""
    rows = []
    for ev in EVENTS:
        if ev.market not in markets or ev.day < today:
            continue
        at = (datetime.combine(ev.day, ev.local_time, ZoneInfo(ev.tz)).isoformat()
              if ev.local_time and ev.tz else None)
        rows.append({
            "date_iso": ev.day.isoformat(),
            "datetime_iso": at,
            "date_label": ev.day.strftime("%a %d %b").upper(),
            "days_away": (ev.day - today).days,
            "market": ev.market,
            "type": "MACRO",
            "ticker": None,
            "event": ev.event,
            "status": ev.status,
            "source": ev.source,
            "source_url": ev.source_url,
        })
    return rows
