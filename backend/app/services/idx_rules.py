"""Indonesia Stock Exchange (IDX / BEI) Trading Rules & Market Mechanics.

References:
- PT Bursa Efek Indonesia (IDX) Trading Rules: https://www.idx.co.id
- Lot size: 1 lot = 100 shares.
- Fraksi Harga (Tick Sizes) & Maksimum Perubahan.
- Auto Rejection Atas (ARA) & Auto Rejection Bawah (ARB):
  - Current regime (pre-2027-01-01): 7% ARB floor across price tiers, Rp 1 minimum price floor.
  - Configurable 2027-01-01 regime switch for upcoming IDX rule changes.
- Regular Session Hours (WIB / UTC+7):
  - Mon-Thu: Session 1 (09:00 - 12:00), Lunch Break (12:00 - 13:30), Session 2 (13:30 - 15:49).
  - Fri: Session 1 (09:00 - 11:30), Lunch Break (11:30 - 14:00), Session 2 (14:00 - 15:49).
"""

from datetime import UTC, date, datetime, time
from typing import TypedDict
from zoneinfo import ZoneInfo

IDX_2027_EFFECTIVE_DATE = date(2027, 1, 1)

IDX_RULE_PROFILES = {
    "PRE_2027": {
        "name": "PRE_2027 (7% ARB / Rp 1 Floor)",
        "min_price": 1.0,
        "ara_tiers": (0.35, 0.25, 0.20),  # <=200, 200-5000, >5000
        "arb_tiers": (0.07, 0.07, 0.07),  # Current 7% ARB limit
    },
    "POST_2027": {
        "name": "POST_2027 (Symmetrical ARA/ARB / Rp 1 Floor)",
        "min_price": 1.0,
        "ara_tiers": (0.35, 0.25, 0.20),
        "arb_tiers": (0.35, 0.25, 0.20),  # Configurable for 2027-01-01 switch
    },
}


class IdxPriceLimits(TypedDict):
    tick_size: int
    ara_price: float
    arb_price: float
    ara_percentage: float
    arb_percentage: float
    min_price_floor: float
    rule_regime: str


class MarketSessionStatus(TypedDict):
    market: str
    is_open: bool
    session_name: str
    current_time_local: str
    timezone: str


def is_idx_stock(ticker: str) -> bool:
    """Return True if the ticker belongs to the Indonesia Stock Exchange."""
    return ticker.upper().endswith(".JK")


def get_idx_tick_size(price: float) -> int:
    """Calculate IDX tick size (fraksi harga) based on current price level."""
    if price < 200:
        return 1
    elif price < 500:
        return 2
    elif price < 2000:
        return 5
    elif price < 5000:
        return 10
    else:
        return 25


def resolve_idx_rule_regime(
    effective_date: date | None = None,
    regime_override: str | None = None,
) -> str:
    """Select active IDX rule profile based on date or explicit override."""
    if regime_override:
        key = regime_override.strip().upper()
        if key in IDX_RULE_PROFILES:
            return key
    ref_date = effective_date or datetime.now(ZoneInfo("Asia/Jakarta")).date()
    return "POST_2027" if ref_date >= IDX_2027_EFFECTIVE_DATE else "PRE_2027"


def calculate_idx_auto_rejection(
    prev_close: float,
    effective_date: date | None = None,
    regime_override: str | None = None,
) -> IdxPriceLimits:
    """Calculate Auto Rejection Atas (ARA) and Auto Rejection Bawah (ARB).

    Current (pre-2027-01-01) rules:
    - Minimum regular market price floor: Rp 1 (since September)
    - ARA: <= Rp 200 (35%), Rp 200-5,000 (25%), > Rp 5,000 (20%)
    - ARB: 7% across tiers (switches to POST_2027 profile on 2027-01-01)
    """
    regime = resolve_idx_rule_regime(effective_date=effective_date, regime_override=regime_override)
    profile = IDX_RULE_PROFILES[regime]
    min_price = float(profile["min_price"])

    if prev_close <= 0:
        return {
            "tick_size": 1,
            "ara_price": 0.0,
            "arb_price": 0.0,
            "ara_percentage": 0.0,
            "arb_percentage": 0.0,
            "min_price_floor": min_price,
            "rule_regime": regime,
        }

    if prev_close <= 200:
        tier_idx = 0
    elif prev_close <= 5000:
        tier_idx = 1
    else:
        tier_idx = 2

    ara_pct_limit = profile["ara_tiers"][tier_idx]
    arb_pct_limit = profile["arb_tiers"][tier_idx]

    raw_ara = prev_close * (1 + ara_pct_limit)
    raw_arb = max(min_price, prev_close * (1 - arb_pct_limit))

    tick = get_idx_tick_size(prev_close)

    # Adjust to nearest tick
    ara_price = round(raw_ara / tick) * tick
    arb_price = round(raw_arb / tick) * tick

    # Ensure ARA >= prev_close and min_price <= ARB <= prev_close
    ara_price = max(prev_close, ara_price)
    arb_price = min(prev_close, max(min_price, arb_price))

    ara_pct = round(((ara_price - prev_close) / prev_close) * 100, 2)
    arb_pct = round(((arb_price - prev_close) / prev_close) * 100, 2)

    return {
        "tick_size": tick,
        "ara_price": float(ara_price),
        "arb_price": float(arb_price),
        "ara_percentage": ara_pct,
        "arb_percentage": arb_pct,
        "min_price_floor": min_price,
        "rule_regime": regime,
    }


def get_market_session_status(market: str = "IDX", now_dt: datetime | None = None) -> MarketSessionStatus:
    """Check whether IDX, SGX, or US markets are open and return detailed session status."""
    market_upper = market.upper()

    if market_upper == "SGX":
        try:
            tz = ZoneInfo("Asia/Singapore")
        except Exception:
            tz = UTC

        now = now_dt or datetime.now(tz)
        local_time = now.time()
        weekday = now.weekday()
        time_str = now.strftime("%Y-%m-%d %H:%M:%S SGT")

        if weekday >= 5:
            return {
                "market": "SGX",
                "is_open": False,
                "session_name": "Weekend Closed",
                "current_time_local": time_str,
                "timezone": "SGT (UTC+8)",
            }

        if time(8, 30) <= local_time < time(9, 0):
            status = "Pre-Opening"
            is_open = False
        elif time(9, 0) <= local_time < time(12, 0):
            status = "Morning Session (Open)"
            is_open = True
        elif time(12, 0) <= local_time < time(13, 0):
            status = "Mid-Day Break"
            is_open = False
        elif time(13, 0) <= local_time < time(17, 0):
            status = "Afternoon Session (Open)"
            is_open = True
        elif time(17, 0) <= local_time < time(17, 16):
            status = "Pre-Close / Closing Routine"
            is_open = False
        else:
            status = "Market Closed"
            is_open = False

        return {
            "market": "SGX",
            "is_open": is_open,
            "session_name": status,
            "current_time_local": time_str,
            "timezone": "SGT (UTC+8)",
        }

    elif market_upper == "IDX":
        try:
            tz = ZoneInfo("Asia/Jakarta")
        except Exception:
            tz = UTC

        now = now_dt or datetime.now(tz)
        local_time = now.time()
        weekday = now.weekday()  # 0=Monday, 6=Sunday

        time_str = now.strftime("%Y-%m-%d %H:%M:%S WIB")

        if weekday >= 5:  # Saturday or Sunday
            return {
                "market": "IDX",
                "is_open": False,
                "session_name": "Weekend Closed",
                "current_time_local": time_str,
                "timezone": "WIB (UTC+7)",
            }

        # Regular sessions: Mon-Thu Session 1 ends 12:00, Fri Session 1 ends 11:30
        session1_end = time(11, 30) if weekday == 4 else time(12, 0)
        session2_start = time(14, 0) if weekday == 4 else time(13, 30)

        if time(8, 45) <= local_time < time(9, 0):
            status = "Pre-Opening"
            is_open = True
        elif time(9, 0) <= local_time < session1_end:
            status = "Session 1 (Open)"
            is_open = True
        elif session1_end <= local_time < session2_start:
            status = "Lunch Break"
            is_open = False
        elif session2_start <= local_time < time(15, 49):
            status = "Session 2 (Open)"
            is_open = True
        elif time(15, 49) <= local_time < time(16, 15):
            status = "Pre-Closing / Post-Trading"
            is_open = False
        else:
            status = "Market Closed"
            is_open = False

        return {
            "market": "IDX",
            "is_open": is_open,
            "session_name": status,
            "current_time_local": time_str,
            "timezone": "WIB (UTC+7)",
        }

    else:
        # US Market (NYSE / NASDAQ in US/Eastern)
        try:
            tz = ZoneInfo("America/New_York")
        except Exception:
            tz = UTC

        now = now_dt or datetime.now(tz)
        local_time = now.time()
        weekday = now.weekday()
        time_str = now.strftime("%Y-%m-%d %H:%M:%S EST/EDT")

        if weekday >= 5:
            return {
                "market": "US",
                "is_open": False,
                "session_name": "Weekend Closed",
                "current_time_local": time_str,
                "timezone": "US/Eastern",
            }

        if time(4, 0) <= local_time < time(9, 30):
            status = "Pre-Market"
            is_open = False
        elif time(9, 30) <= local_time < time(16, 0):
            status = "Regular Hours (Open)"
            is_open = True
        elif time(16, 0) <= local_time < time(20, 0):
            status = "After-Hours"
            is_open = False
        else:
            status = "Market Closed"
            is_open = False

        return {
            "market": "US",
            "is_open": is_open,
            "session_name": status,
            "current_time_local": time_str,
            "timezone": "US/Eastern",
        }
