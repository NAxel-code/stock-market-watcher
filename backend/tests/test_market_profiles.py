"""Market profiles served from the API: sessions in SGT, 2026–27 holidays, settlement and price limits."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.services import market_profiles, yahoo_finance

SGT = ZoneInfo("Asia/Singapore")


def _weekday_holidays(code: str, year: int) -> dict[str, dict]:
    return {
        h["date"]: h
        for h in market_profiles.holidays(code)
        if h["date"].startswith(str(year)) and date.fromisoformat(h["date"]).weekday() < 5
    }


def test_sgx_2027_holidays_follow_mom_with_monday_substitute() -> None:
    h = _weekday_holidays("SGX", 2027)
    assert set(h) == {
        "2027-01-01", "2027-02-08", "2027-03-10", "2027-03-26",
        "2027-05-17", "2027-05-20", "2027-08-09", "2027-10-28",
    }
    assert "mom.gov.sg" in h["2027-02-08"]["source"]
    assert all(date.fromisoformat(d).weekday() < 5 for d in (x["date"] for x in market_profiles.holidays("SGX")))


def test_idx_trading_days_match_bei_totals() -> None:
    # BEI: 239 trading days in 2026, 241 in 2027 (Peng-00169/BEI.POP/09-2026); both years have 261 weekdays.
    assert len(_weekday_holidays("IDX", 2026)) == 261 - 239
    h27 = _weekday_holidays("IDX", 2027)
    assert len(h27) == 261 - 241
    assert h27["2027-03-10"]["name"].startswith("Idul Fitri")
    assert "Peng-00169" in h27["2027-12-31"]["source"]


def test_nyse_holidays_and_early_close() -> None:
    assert "2027-11-25" in _weekday_holidays("US", 2027)
    day = market_profiles.trading_day("US", date(2027, 11, 26))
    assert day["is_trading_day"] is True
    assert day["sessions"][-1]["end_local"] == "13:00"


def test_sessions_are_converted_to_sgt_with_us_daylight_saving() -> None:
    winter = market_profiles.trading_day("US", date(2026, 12, 8))
    summer = market_profiles.trading_day("US", date(2026, 7, 8))
    assert winter["sessions"][0]["start_sgt"].startswith("2026-12-08T22:30")
    assert summer["sessions"][0]["start_sgt"].startswith("2026-07-08T21:30")


def test_idx_friday_sessions_differ() -> None:
    fri = market_profiles.trading_day("IDX", date(2026, 12, 11))
    thu = market_profiles.trading_day("IDX", date(2026, 12, 10))
    assert [(s["start_local"], s["end_local"]) for s in fri["sessions"]] == [("09:00", "11:30"), ("14:00", "15:50")]
    assert [(s["start_local"], s["end_local"]) for s in thu["sessions"]] == [("09:00", "12:00"), ("13:30", "15:50")]
    assert fri["sessions"][0]["start_sgt"].startswith("2026-12-11T10:00")


def test_holiday_is_not_a_trading_day() -> None:
    day = market_profiles.trading_day("SGX", date(2027, 2, 8))
    assert day["is_trading_day"] is False
    assert day["sessions"] == []
    assert day["holiday"]


def test_status_endpoint_honours_holidays() -> None:
    status = yahoo_finance.get_all_market_statuses(now=datetime(2027, 2, 8, 10, 0, tzinfo=SGT))
    assert status.sgx.is_open is False
    assert "Holiday" in status.sgx.session_name


def test_markets_endpoints(client: TestClient) -> None:
    res = client.get("/api/v1/markets", params={"date": "2026-12-11"})
    assert res.status_code == 200
    body = res.json()
    assert {m["code"] for m in body["markets"]} == {"US", "SGX", "IDX", "LSE"}
    for m in body["markets"]:
        assert m["timezone"] and m["settlement"]["cycle"] and m["price_limits"]
        assert m["today"]["date"] == "2026-12-11"
    benchmarks = {m["code"]: m["benchmark"] for m in body["markets"]}
    assert benchmarks["US"] == {"ticker": "^GSPC", "name": "S&P 500"}
    assert benchmarks["SGX"]["ticker"] == "^STI" and benchmarks["IDX"]["ticker"] == "^JKSE"
    assert benchmarks["LSE"] is None  # no benchmark recorded: the browser shows none rather than guessing

    sgx = client.get("/api/v1/markets/sgx", params={"date": "2027-02-08"}).json()
    assert sgx["today"]["is_trading_day"] is False
    assert any(h["date"] == "2027-02-08" for h in sgx["holidays"])
    assert client.get("/api/v1/markets/JPX").status_code == 404
    assert client.get("/api/v1/markets/SGX", params={"date": "not-a-date"}).status_code == 422


def test_profile_has_the_previous_day_for_sessions_past_midnight_sgt() -> None:
    p = market_profiles.profile("US", on=date(2026, 12, 8))  # Tuesday in New York
    prev = p["previous_day"]
    assert prev["date"] == "2026-12-07" and prev["is_trading_day"]
    # Monday's NYSE session runs 22:30 Mon to 05:00 Tue SGT: it ends inside Tuesday's SGT day
    assert prev["sessions"][-1]["end_sgt"].startswith("2026-12-08T05:00")

