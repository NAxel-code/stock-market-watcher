"""Market profiles: the one home for trading sessions, holidays, settlement and price-limit rules.

Sessions are kept in each exchange's local time and converted to SGT for a given date, so daylight saving
in New York and London is handled per day. Holidays cover 2026–27:

- NYSE and LSE: exchange_calendars (XNYS, XLON), rule-based.
- SGX 2026 and IDX 2026: exchange_calendars (XSES, XIDX).
- SGX 2027: MOM's gazetted public holidays, published 18 Jun 2026 (weekdays only; a Sunday holiday moves
  to Monday, a Saturday holiday does not).
- IDX 2027: BEI announcement Peng-00169/BEI.POP/09-2026 (16 Sep 2026); Peng-00171 corrected one description
  and changed no dates. Read via Fortune IDN and Pintu, which agree on all 20 dates; idx.co.id refuses
  automated reads.

Half-day sessions are only known for NYSE and LSE (from the calendars); none are recorded for SGX or IDX.
"""

from datetime import date, datetime, time, timedelta
from functools import cache
from zoneinfo import ZoneInfo

SGT = ZoneInfo("Asia/Singapore")
RANGE_START, RANGE_END = "2026-01-01", "2027-12-31"

_LIB = "exchange_calendars 4.13.4"
_MOM_2027 = "MOM, Public Holidays for 2027 (18 Jun 2026): https://www.mom.gov.sg/newsroom/press-releases/2026/0618-public-holidays-for-2027"
_BEI_2027 = "BEI Peng-00169/BEI.POP/09-2026, Kalender Libur Bursa 2027 (via fortuneidn.com and pintu.co.id)"

Session = tuple[str, str, str]  # name, start HH:MM, end HH:MM (local)

PROFILES: dict[str, dict] = {
    "US": {
        "name": "NYSE / Nasdaq",
        "timezone": "America/New_York",
        "yahoo_delay_min": 0,
        "calendar": "XNYS",
        "early_close": "13:00",
        "sessions": {d: [("Regular", "09:30", "16:00")] for d in range(5)},
        "sessions_source": "NYSE hours and calendars: https://www.nyse.com/markets/hours-calendars",
        "settlement": {
            "cycle": "T+1",
            "since": "2024-05-28",
            "source": "SEC Release 34-96930 (shortening the settlement cycle)",
        },
        "price_limits": [
            {"rule": "Limit Up-Limit Down bands per stock, by tier and price", "source": "Regulation NMS LULD Plan"},
            {"rule": "Market-wide circuit breakers at S&P 500 declines of 7%, 13% and 20%", "source": "NYSE Rule 7.12"},
        ],
    },
    "SGX": {
        "name": "Singapore Exchange (SGX-ST)",
        "timezone": "Asia/Singapore",
        "yahoo_delay_min": 10,
        "calendar": "XSES",
        "early_close": None,
        "sessions": {d: [("Morning", "09:00", "12:00"), ("Afternoon", "13:00", "17:00")] for d in range(5)},
        "sessions_source": "SGX-ST Rules, trading phases; mid-day break 12:00–13:00 since 13 Nov 2017: https://rulebook.sgx.com/node/9044",
        "settlement": {
            "cycle": "T+2",
            "since": "2018-12-10",
            "source": "SGX post-trade framework (DBS Vickers): https://www.dbs.com.sg/vickers/sgxposttrademodernisation.page",
        },
        "price_limits": [
            {
                "rule": "Circuit breaker at ±10% of the reference price, then a 5-minute cooling-off",
                "source": "SGX-ST Rule 8.10A: https://rulebook.sgx.com/node/6292",
            },
        ],
    },
    "IDX": {
        "name": "Indonesia Stock Exchange (BEI)",
        "timezone": "Asia/Jakarta",
        "yahoo_delay_min": 10,
        "calendar": "XIDX",
        "early_close": None,
        "sessions": {
            **{d: [("Session 1", "09:00", "12:00"), ("Session 2", "13:30", "15:50")] for d in range(4)},
            4: [("Session 1", "09:00", "11:30"), ("Session 2", "14:00", "15:50")],
        },
        "sessions_source": "IDX trading hours (Mon–Thu and Friday sessions), as recorded in app.services.idx_rules",
        "settlement": {
            "cycle": "T+2",
            "since": "2018-11-26",
            "source": "KSEI, IDX T+2 settlement cycle change: https://www.ksei.co.id/files/idx-tplus2-settlement-cycle-change.pdf",
        },
        "price_limits": [
            {
                "rule": "Auto rejection: ARA 35% / 25% / 20% by price tier (≤Rp200, ≤Rp5,000, above); "
                "ARB 7% until 31 Dec 2026, symmetric with ARA from 1 Jan 2027; minimum price Rp1",
                "source": "IDX press release 2734 and Kep-00157/BEI/10-2026, as applied in app.services.idx_rules",
            },
        ],
    },
    "LSE": {
        "name": "London Stock Exchange",
        "timezone": "Europe/London",
        "yahoo_delay_min": 15,
        "calendar": "XLON",
        "early_close": "12:30",
        "sessions": {d: [("Continuous", "08:00", "16:30")] for d in range(5)},
        "sessions_source": "London Stock Exchange business days and hours: https://www.londonstockexchange.com",
        "settlement": {
            "cycle": "T+2",
            "since": "2014-10-06",
            "source": "EU/UK CSDR settlement discipline; the UK plans T+1 from 11 Oct 2027",
        },
        "price_limits": [
            {"rule": "Automatic execution suspension periods per instrument; thresholds not recorded", "source": "LSE"},
        ],
    },
}

# SGX 2027: MOM gazetted holidays on weekdays. 6–7 Feb (Sat–Sun): 8 Feb is the Monday holiday.
# Labour Day (Sat 1 May) and Christmas (Sat 25 Dec) fall on Saturdays and have no substitute.
_SGX_2027 = [
    ("2027-01-01", "New Year's Day"),
    ("2027-02-08", "Chinese New Year (Monday in lieu of Sunday 7 Feb)"),
    ("2027-03-10", "Hari Raya Puasa"),
    ("2027-03-26", "Good Friday"),
    ("2027-05-17", "Hari Raya Haji"),
    ("2027-05-20", "Vesak Day"),
    ("2027-08-09", "National Day"),
    ("2027-10-28", "Deepavali"),
]

_IDX_2027 = [
    ("2027-01-01", "Tahun Baru 2027 Masehi"),
    ("2027-01-05", "Isra Mikraj Nabi Muhammad SAW 1448 H"),
    ("2027-02-05", "Cuti Bersama Tahun Baru Imlek 2578 Kongzili"),
    ("2027-03-08", "Hari Suci Nyepi (Tahun Baru Saka 1949)"),
    ("2027-03-09", "Cuti Bersama Idul Fitri 1448 H"),
    ("2027-03-10", "Idul Fitri 1448 H"),
    ("2027-03-11", "Idul Fitri 1448 H"),
    ("2027-03-12", "Cuti Bersama Idul Fitri 1448 H"),
    ("2027-03-15", "Cuti Bersama Idul Fitri 1448 H"),
    ("2027-03-25", "Cuti Bersama Wafat Yesus Kristus"),
    ("2027-03-26", "Wafat Yesus Kristus"),
    ("2027-05-06", "Kenaikan Yesus Kristus"),
    ("2027-05-17", "Idul Adha 1448 H"),
    ("2027-05-18", "Cuti Bersama Idul Adha 1448 H"),
    ("2027-05-19", "Cuti Bersama Hari Raya Waisak 2571 BE"),
    ("2027-05-20", "Hari Raya Waisak 2571 BE"),
    ("2027-06-01", "Hari Lahir Pancasila"),
    ("2027-08-17", "Proklamasi Kemerdekaan"),
    ("2027-12-24", "Cuti Bersama Kelahiran Yesus Kristus"),
    ("2027-12-31", "Libur Bursa"),
]

_LIBRARY_YEARS = {"US": (2026, 2027), "LSE": (2026, 2027), "SGX": (2026,), "IDX": (2026,)}
_MANUAL = {"SGX": (_SGX_2027, _MOM_2027), "IDX": (_IDX_2027, _BEI_2027)}


def _check(code: str) -> str:
    key = (code or "").strip().upper()
    if key not in PROFILES:
        raise KeyError(code)
    return key


@cache
def _library_holidays(code: str) -> tuple[dict, frozenset[str]]:
    """Holidays and early-close dates from exchange_calendars for the years it is trusted for."""
    import exchange_calendars as xc  # imported lazily: building calendars is slow

    years = _LIBRARY_YEARS[code]
    end = f"{years[-1]}-12-31"
    cal = xc.get_calendar(PROFILES[code]["calendar"], start=RANGE_START, end=end)
    found: dict[str, str | None] = {}
    if cal.regular_holidays is not None:
        for ts, name in cal.regular_holidays.holidays(start=RANGE_START, end=end, return_name=True).items():
            found[ts.date().isoformat()] = name
    for ts in cal.adhoc_holidays:
        d = datetime.fromisoformat(str(ts)[:10]).date()
        if years[0] <= d.year <= years[-1]:
            found.setdefault(d.isoformat(), None)
    early = frozenset(ts.date().isoformat() for ts in cal.early_closes)
    return found, early


@cache
def _holiday_map(code: str) -> dict[str, dict]:
    lib, _ = _library_holidays(code)
    out = {
        d: {"date": d, "name": name or "Exchange holiday", "source": _LIB}
        for d, name in lib.items()
        if date.fromisoformat(d).weekday() < 5
    }
    if code in _MANUAL:
        rows, source = _MANUAL[code]
        out.update({d: {"date": d, "name": name, "source": source} for d, name in rows})
    return dict(sorted(out.items()))


def holidays(code: str) -> list[dict]:
    """Weekday exchange holidays for 2026–27, each with a name and source."""
    return list(_holiday_map(_check(code)).values())


def _at(d: date, hhmm: str, tz: ZoneInfo) -> datetime:
    return datetime.combine(d, time.fromisoformat(hhmm), tzinfo=tz)


def trading_day(code: str, d: date) -> dict:
    """Sessions for one date, in local time and in SGT; empty on weekends and holidays."""
    key = _check(code)
    profile = PROFILES[key]
    tz = ZoneInfo(profile["timezone"])
    holiday = _holiday_map(key).get(d.isoformat())
    _, early = _library_holidays(key)
    is_early = d.isoformat() in early and profile["early_close"] is not None

    sessions: list[dict] = []
    if d.weekday() < 5 and holiday is None:
        templates = [list(s) for s in profile["sessions"][d.weekday()]]
        if is_early:
            templates[-1][2] = profile["early_close"]
        for name, start, end in templates:
            sessions.append(
                {
                    "name": name,
                    "start_local": start,
                    "end_local": end,
                    "start_sgt": _at(d, start, tz).astimezone(SGT).isoformat(),
                    "end_sgt": _at(d, end, tz).astimezone(SGT).isoformat(),
                }
            )
    return {
        "date": d.isoformat(),
        "is_trading_day": bool(sessions),
        "holiday": holiday["name"] if holiday else None,
        "early_close": bool(sessions) and is_early,
        "sessions": sessions,
    }


def holiday_now(code: str, now: datetime | None = None) -> str | None:
    """Name of today's holiday in the exchange's own time zone, if it is one."""
    key = _check(code)
    tz = ZoneInfo(PROFILES[key]["timezone"])
    local = (now or datetime.now(tz)).astimezone(tz)
    h = _holiday_map(key).get(local.date().isoformat())
    return h["name"] if h else None


def in_session(code: str, now: datetime | None = None) -> bool:
    """True while one of today's sessions is running (holidays, breaks and weekends are False)."""
    key = _check(code)
    tz = ZoneInfo(PROFILES[key]["timezone"])
    local = (now or datetime.now(tz)).astimezone(tz)
    for s in trading_day(key, local.date())["sessions"]:
        if _at(local.date(), s["start_local"], tz) <= local < _at(local.date(), s["end_local"], tz):
            return True
    return False


def yahoo_delay_minutes(code: str) -> int:
    """Minutes Yahoo Finance delays this exchange's prices (its exchangeDataDelayedBy; US is Nasdaq real time)."""
    return PROFILES[_check(code)]["yahoo_delay_min"]


def _benchmark(code: str) -> dict | None:
    """The market's benchmark index from the instrument registry (S3: the browser no longer types it in)."""
    from app.services import market_universe, registry

    ticker = market_universe.INDEX_FOR.get(code)
    inst = registry.get(ticker) if ticker else None
    return {"ticker": inst.ticker, "name": inst.name} if inst else None


def profile(code: str, on: date | None = None) -> dict:
    key = _check(code)
    p = PROFILES[key]
    today = on or datetime.now(ZoneInfo(p["timezone"])).date()
    return {
        "code": key,
        "name": p["name"],
        "timezone": p["timezone"],
        "benchmark": _benchmark(key),
        "sessions_source": p["sessions_source"],
        "settlement": p["settlement"],
        "price_limits": p["price_limits"],
        # P6: yesterday's sessions too, so a ruler over the SGT day can draw a US session that ends after midnight SGT
        "previous_day": trading_day(key, today - timedelta(days=1)),
        "today": trading_day(key, today),
        "next_7_days": [trading_day(key, today + timedelta(days=i)) for i in range(1, 8)],
        "holidays": holidays(key),
        "half_days_recorded": p["early_close"] is not None,
    }


def all_profiles(on: date | None = None) -> list[dict]:
    return [profile(code, on) for code in PROFILES]
