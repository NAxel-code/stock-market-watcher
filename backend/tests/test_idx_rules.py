from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.services.idx_rules import (
    calculate_idx_auto_rejection,
    get_idx_tick_size,
    get_market_session_status,
    is_idx_stock,
)


def test_is_idx_stock() -> None:
    assert is_idx_stock("BBCA.JK") is True
    assert is_idx_stock("tlkm.jk") is True
    assert is_idx_stock("AAPL") is False
    assert is_idx_stock("^GSPC") is False


def test_get_idx_tick_size() -> None:
    assert get_idx_tick_size(150) == 1
    assert get_idx_tick_size(250) == 2
    assert get_idx_tick_size(1000) == 5
    assert get_idx_tick_size(3500) == 10
    assert get_idx_tick_size(10000) == 25


def test_calculate_idx_auto_rejection_current_pre_2027_rules() -> None:
    # Current PRE_2027 regime: 7% ARB across tiers, Rp 1 minimum floor
    limits_low = calculate_idx_auto_rejection(100.0, effective_date=date(2026, 11, 28))
    assert limits_low["tick_size"] == 1
    assert limits_low["ara_price"] == 135.0
    assert limits_low["arb_price"] == 93.0
    assert limits_low["ara_percentage"] == 35.0
    assert limits_low["arb_percentage"] == -7.0
    assert limits_low["min_price_floor"] == 1.0
    assert limits_low["rule_regime"] == "PRE_2027"

    # Low price near Rp 1 floor (no longer clamped at Rp 50)
    limits_penny = calculate_idx_auto_rejection(10.0, effective_date=date(2026, 11, 28))
    assert limits_penny["arb_price"] == 9.0
    assert limits_penny["min_price_floor"] == 1.0

    # Mid price Rp 1000 -> ARA +25%, ARB -7%
    limits_mid = calculate_idx_auto_rejection(1000.0, effective_date=date(2026, 11, 28))
    assert limits_mid["ara_price"] == 1250.0
    assert limits_mid["arb_price"] == 930.0


def test_calculate_idx_auto_rejection_post_2027_switch() -> None:
    # Configurable 2027-01-01 regime switch
    limits = calculate_idx_auto_rejection(10000.0, effective_date=date(2027, 1, 1))
    assert limits["rule_regime"] == "POST_2027"
    assert limits["tick_size"] == 25
    assert limits["ara_price"] == 12000.0
    assert limits["arb_price"] == 8000.0


def test_calculate_idx_auto_rejection_zero() -> None:
    limits = calculate_idx_auto_rejection(0.0)
    assert limits["ara_price"] == 0.0
    assert limits["arb_price"] == 0.0


def test_get_market_session_status_idx_weekend() -> None:
    tz = ZoneInfo("Asia/Jakarta")
    dt = datetime(2026, 10, 3, 10, 0, tzinfo=tz)  # Saturday
    status = get_market_session_status("IDX", now_dt=dt)
    assert status["is_open"] is False
    assert "Weekend" in status["session_name"]


def test_get_market_session_status_idx_session1_mon_thu_vs_fri() -> None:
    tz = ZoneInfo("Asia/Jakarta")
    # Tuesday 11:45 AM WIB -> Session 1 is OPEN until 12:00 Mon-Thu
    dt_tue = datetime(2026, 10, 6, 11, 45, tzinfo=tz)
    status_tue = get_market_session_status("IDX", now_dt=dt_tue)
    assert status_tue["is_open"] is True
    assert "Session 1" in status_tue["session_name"]

    # Friday 11:45 AM WIB -> Lunch Break (Session 1 ends 11:30 on Fri)
    dt_fri = datetime(2026, 10, 9, 11, 45, tzinfo=tz)
    status_fri = get_market_session_status("IDX", now_dt=dt_fri)
    assert status_fri["is_open"] is False
    assert "Lunch" in status_fri["session_name"]


def test_get_market_session_status_us_regular_hours() -> None:
    tz = ZoneInfo("America/New_York")
    dt = datetime(2026, 10, 6, 11, 0, tzinfo=tz)
    status = get_market_session_status("US", now_dt=dt)
    assert status["is_open"] is True
    assert "Regular Hours" in status["session_name"]
