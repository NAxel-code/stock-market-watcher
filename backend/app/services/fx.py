"""FX service (D4): the one home for exchange rates.

One snapshot of USD legs (USD per SGD, IDR, JPY, EUR) from Yahoo Finance, each with its own as-of time.
Every other rate, including crosses like SGD/IDR, is derived from that snapshot, so two pages can never show
two different SGD/IDR rates. A leg that cannot be fetched is `not_connected` with a reason: there is no
typed-in fallback rate.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from typing import Any

import pandas as pd
import yfinance as yf
from cachetools import TTLCache

SOURCE = "Yahoo Finance"

# currency -> (Yahoo symbol, quoted as currency-per-USD?) EURUSD=X is USD per EUR, so it is inverted.
LEGS: dict[str, tuple[str, bool]] = {
    "SGD": ("USDSGD=X", True),
    "IDR": ("USDIDR=X", True),
    "JPY": ("USDJPY=X", True),
    "EUR": ("EURUSD=X", False),
}

PAIRS: list[tuple[str, str]] = [
    ("USD", "SGD"),
    ("USD", "IDR"),
    ("USD", "JPY"),
    ("SGD", "IDR"),
    ("SGD", "JPY"),
    ("EUR", "USD"),
]

_snapshot_cache: TTLCache = TTLCache(maxsize=1, ttl=60)
_history_cache: TTLCache = TTLCache(maxsize=8, ttl=6 * 3600)


class FXUnavailable(Exception):
    """A rate needed for this conversion is not connected right now."""


def _fetch_leg(currency: str) -> dict[str, Any]:
    """USD -> currency from Yahoo, with Yahoo's own market time."""
    symbol, per_usd = LEGS[currency]
    base = {"currency": currency, "symbol": symbol}
    try:
        info = yf.Ticker(symbol).info
        price = info.get("regularMarketPrice")
        prev = info.get("regularMarketPreviousClose") or info.get("previousClose")
        ts = info.get("regularMarketTime")
        if not price or price <= 0 or not ts:
            raise ValueError("no price or time in the response")
        rate = float(price) if per_usd else 1.0 / float(price)
        previous = (float(prev) if per_usd else 1.0 / float(prev)) if prev and prev > 0 else None
        return {
            **base,
            "rate": rate,
            "previous_close": previous,
            "as_of": datetime.fromtimestamp(int(ts), UTC).isoformat(),
            "status": "ok",
            "reason": None,
        }
    except Exception as exc:
        return {
            **base,
            "rate": None,
            "previous_close": None,
            "as_of": None,
            "status": "not_connected",
            "reason": f"{SOURCE} did not return {symbol}: {exc}",
        }


def _legs() -> dict[str, dict[str, Any]]:
    if "legs" not in _snapshot_cache:
        with ThreadPoolExecutor(max_workers=len(LEGS)) as pool:
            fetched = list(pool.map(_fetch_leg, LEGS))
        _snapshot_cache["legs"] = {leg["currency"]: leg for leg in fetched}
    return _snapshot_cache["legs"]


def _usd_to(currency: str, legs: dict[str, dict[str, Any]], field: str = "rate") -> float:
    if currency == "USD":
        return 1.0
    if currency not in legs:
        raise ValueError(f"Unsupported currency {currency}; supported: USD, {', '.join(LEGS)}")
    leg = legs[currency]
    value = leg.get(field)
    if leg["status"] != "ok" or value is None:
        raise FXUnavailable(f"USD/{currency} is not connected: {leg['reason'] or 'no previous close'}")
    return value


def _pair(frm: str, to: str, legs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    used = [LEGS[c][0] for c in (frm, to) if c != "USD"]
    row: dict[str, Any] = {"pair": f"{frm}/{to}", "from_currency": frm, "to_currency": to, "derived_from": used}
    try:
        rate = _usd_to(to, legs) / _usd_to(frm, legs)
    except FXUnavailable as exc:
        return {**row, "rate": None, "change": None, "change_percent": None, "as_of": None,
                "status": "not_connected", "reason": str(exc)}
    try:
        prev = _usd_to(to, legs, "previous_close") / _usd_to(frm, legs, "previous_close")
        change, change_pct = rate - prev, (rate - prev) / prev * 100.0
    except FXUnavailable:
        change = change_pct = None
    times = [legs[c]["as_of"] for c in (frm, to) if c != "USD"]
    return {**row, "rate": rate, "change": change, "change_percent": change_pct,
            "as_of": min(times), "status": "ok", "reason": None}


def snapshot() -> dict[str, Any]:
    legs = _legs()
    times = [leg["as_of"] for leg in legs.values() if leg["status"] == "ok"]
    return {
        "base": "USD",
        "source": SOURCE,
        "as_of": min(times) if times else None,
        "legs": list(legs.values()),
        "pairs": [_pair(f, t, legs) for f, t in PAIRS],
    }


def rate(frm: str, to: str) -> dict[str, Any]:
    """Rate to convert one unit of `frm` into `to`. Raises ValueError (unknown) or FXUnavailable."""
    f, t = frm.strip().upper(), to.strip().upper()
    if f == t:
        return {"rate": 1.0, "as_of": datetime.now(UTC).isoformat(), "source": "identity"}
    legs = _legs()
    for c in (f, t):
        if c != "USD" and c not in legs:
            raise ValueError(f"Unsupported currency {c}; supported: USD, {', '.join(LEGS)}")
    row = _pair(f, t, legs)
    if row["status"] != "ok":
        raise FXUnavailable(row["reason"])
    return {"rate": row["rate"], "as_of": row["as_of"], "source": SOURCE}


def _usd_to_on(currency: str, day: date) -> float:
    """USD -> currency at Yahoo's daily close on `day`, or the last close before it (weekends, holidays)."""
    if currency == "USD":
        return 1.0
    if currency not in LEGS:
        raise ValueError(f"Unsupported currency {currency}; supported: USD, {', '.join(LEGS)}")
    symbol, per_usd = LEGS[currency]
    if currency not in _history_cache:
        try:
            closes = yf.Ticker(symbol).history(period="10y", interval="1d")["Close"].dropna()
        except Exception as exc:
            raise FXUnavailable(f"{SOURCE} has no history for {symbol}: {exc}") from exc
        _history_cache[currency] = pd.Series(
            {ts.date(): float(v) if per_usd else 1.0 / float(v) for ts, v in closes.items()}, dtype=float
        ).sort_index()
    series = _history_cache[currency]
    before = series[series.index <= day]
    if before.empty:
        raise FXUnavailable(f"{SOURCE} has no {symbol} close on or before {day.isoformat()}")
    return float(before.iloc[-1])


def historical_rate(frm: str, to: str, day: date) -> float:
    """Rate to convert one unit of `frm` into `to` at the close on `day`. Raises ValueError or FXUnavailable."""
    f, t = frm.strip().upper(), to.strip().upper()
    return 1.0 if f == t else _usd_to_on(t, day) / _usd_to_on(f, day)

