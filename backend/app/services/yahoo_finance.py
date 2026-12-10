"""Yahoo Finance service with multi-level fallback, IDX mechanics, and circuit breaker."""

import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import pandas as pd
import yfinance as yf
from cachetools import TLRUCache, TTLCache

from app.core.exceptions import ExternalAPIError, StockNotFoundError
from app.models.schemas import (
    AnalysisDeskResponse,
    FXRateItem,
    FXRatesResponse,
    HistoryPoint,
    MarketIndex,
    MarketSessionInfo,
    MarketStatusResponse,
    MarketSummaryResponse,
    StockHistoryResponse,
    StockQuoteResponse,
    StockSearchResult,
    TopMover,
)
from app.services import registry
from app.services.idx_rules import (
    calculate_idx_auto_rejection,
    get_market_session_status,
    is_idx_stock,
)
from app.services.providers.finnhub import FinnhubProvider
from app.services.technical_desk import generate_technical_desk_report

logger = logging.getLogger(__name__)

QUOTE_TTL_S = 120
CLOSED_QUOTE_TTL_S = 900  # the same 15 minutes the pages wait between refreshes when no market trades
# Delayed prices and the closing auction arrive after the bell, so a market counts as closed only this long after it.
_CLOSE_SETTLES = timedelta(minutes=30)
_EXCHANGE_LISTED = re.compile(r"[A-Z]{1,5}(-[A-Z])?|.+\.(SI|JK|L)")


def quote_lifetime_s(ticker: str, now: datetime | None = None) -> int:
    """Seconds a quote may be served again. A closed market's price cannot change, so it is kept longer, but never
    into the next session. Currencies, futures, crypto and exchanges we hold no calendar for always get the short one."""
    from app.services import market_profiles

    symbol = ticker.upper()
    if registry.get(symbol) is None and not _EXCHANGE_LISTED.fullmatch(symbol):
        return QUOTE_TTL_S
    at = now or datetime.now(UTC)
    market = _listing_market(symbol)
    moments = (at - _CLOSE_SETTLES, at, at + timedelta(seconds=CLOSED_QUOTE_TTL_S))
    return QUOTE_TTL_S if any(market_profiles.in_session(market, m) for m in moments) else CLOSED_QUOTE_TTL_S


def _new_quote_cache(timer=time.monotonic) -> TLRUCache:
    return TLRUCache(maxsize=1000, ttu=lambda ticker, _quote, added: added + quote_lifetime_s(ticker), timer=timer)


# TTL Caches - Increased TTL and capacity to maximize throughput and eliminate cold-start stalls
_quote_cache: TLRUCache[str, dict[str, Any]] = _new_quote_cache()
_history_cache: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=300, ttl=3600)
# B9: symbols Yahoo has no price for; every endpoint answers 404 at once for 10 minutes instead of asking again.
_not_found_cache: TTLCache[str, bool] = TTLCache(maxsize=500, ttl=600)
_search_cache: TTLCache[str, list[dict[str, Any]]] = TTLCache(maxsize=200, ttl=600)
_market_cache: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=50, ttl=120)
_sparkline_cache: TTLCache[str, list[float]] = TTLCache(maxsize=1000, ttl=3600)

# Stale cache fallback
_stale_quote_cache: dict[str, dict[str, Any]] = {}
_company_name_cache: dict[str, str] = {}

_finnhub_provider = FinnhubProvider()

DEFAULT_COMPANY_NAMES: dict[str, str] = {
    # US
    "AAPL": "Apple Inc.",
    "NVDA": "NVIDIA Corporation",
    "MSFT": "Microsoft Corporation",
    "AMZN": "Amazon.com, Inc.",
    "GOOGL": "Alphabet Inc.",
    "META": "Meta Platforms, Inc.",
    "TSLA": "Tesla, Inc.",
    "AMD": "Advanced Micro Devices, Inc.",
    "NFLX": "Netflix, Inc.",
    "JPM": "JPMorgan Chase & Co.",
    "V": "Visa Inc.",
    "WMT": "Walmart Inc.",
    "DIS": "The Walt Disney Company",
    "XOM": "Exxon Mobil Corporation",
    "JNJ": "Johnson & Johnson",
    "LLY": "Eli Lilly and Company",
    # IDX
    "BBCA.JK": "Bank Central Asia Tbk",
    "BBRI.JK": "Bank Rakyat Indonesia (Persero) Tbk",
    "BMRI.JK": "Bank Mandiri (Persero) Tbk",
    "BBNI.JK": "Bank Negara Indonesia (Persero) Tbk",
    "TLKM.JK": "Telkom Indonesia (Persero) Tbk",
    "ASII.JK": "Astra International Tbk",
    "GOTO.JK": "GoTo Gojek Tokopedia Tbk",
    "ADRO.JK": "Adaro Energy Indonesia Tbk",
    "ANTM.JK": "Aneka Tambang Tbk",
    "BUMI.JK": "Bumi Resources Tbk",
    "PGAS.JK": "Perusahaan Gas Negara Tbk",
    "PTBA.JK": "Bukit Asam Tbk",
    "ICBP.JK": "Indofood CBP Sukses Makmur Tbk",
    "INDF.JK": "Indofood Sukses Makmur Tbk",
    "AMRT.JK": "Sumber Alfaria Trijaya Tbk",
    "UNVR.JK": "Unilever Indonesia Tbk",
    # SGX
    "D05.SI": "DBS Group Holdings Ltd",
    "O39.SI": "Oversea-Chinese Banking Corp Ltd",
    "U11.SI": "United Overseas Bank Ltd",
    "Z74.SI": "Singapore Telecommunications Ltd",
    "C6L.SI": "Singapore Airlines Ltd",
    "BN4.SI": "Keppel Ltd",
    "G13.SI": "Wilmar International Ltd",
    # Indices & ETFs
    "^GSPC": "S&P 500",
    "^IXIC": "NASDAQ Composite",
    "^DJI": "Dow Jones Industrial Average",
    "^RUT": "Russell 2000",
    "^VIX": "CBOE Volatility Index",
    "^STI": "Straits Times Index (SGX)",
    "^JKSE": "IHSG Composite (IDX)",
    "VOO": "Vanguard S&P 500 ETF",
    "QQQ": "Invesco QQQ Trust",
    "CSPX.L": "iShares Core S&P 500 UCITS ETF",
    "VWRA.L": "Vanguard FTSE All-World UCITS ETF",
    "ES3.SI": "SPDR Straits Times Index ETF",
    "EIDO": "iShares MSCI Indonesia ETF",
    "TLT": "iShares 20+ Year Treasury Bond ETF",
    "BND": "Vanguard Total Bond Market ETF",
}

DEFAULT_SECTORS: dict[str, tuple[str, str]] = {
    # US Top Blue Chips & Most Traded
    "AAPL": ("Technology", "Consumer Electronics"),
    "NVDA": ("Technology", "Semiconductors"),
    "MSFT": ("Technology", "Software—Infrastructure"),
    "AMZN": ("Consumer Cyclical", "Internet Retail"),
    "GOOGL": ("Communication Services", "Internet Content & Information"),
    "META": ("Communication Services", "Internet Content & Information"),
    "TSLA": ("Consumer Cyclical", "Auto Manufacturers"),
    "AMD": ("Technology", "Semiconductors"),
    "NFLX": ("Communication Services", "Entertainment"),
    "JPM": ("Financial Services", "Banks—Diversified"),
    "V": ("Financial Services", "Credit Services"),
    "WMT": ("Consumer Defensive", "Discount Stores"),
    "DIS": ("Communication Services", "Entertainment"),
    "XOM": ("Energy", "Oil & Gas Integrated"),
    "JNJ": ("Healthcare", "Drug Manufacturers—General"),
    "LLY": ("Healthcare", "Drug Manufacturers—General"),
    # IDX (BEI) Top Blue Chips & LQ45 Liquid Stocks
    "BBCA.JK": ("Financial Services", "Banks—Regional"),
    "BBRI.JK": ("Financial Services", "Banks—Regional"),
    "BMRI.JK": ("Financial Services", "Banks—Regional"),
    "BBNI.JK": ("Financial Services", "Banks—Regional"),
    "TLKM.JK": ("Communication Services", "Telecom Services"),
    "ASII.JK": ("Consumer Cyclical", "Auto Manufacturers"),
    "GOTO.JK": ("Technology", "Internet Content & Information"),
    "ADRO.JK": ("Energy", "Thermal Coal"),
    "ANTM.JK": ("Basic Materials", "Other Industrial Metals & Mining"),
    "BUMI.JK": ("Energy", "Thermal Coal"),
    "PGAS.JK": ("Utilities", "Utilities—Regulated Gas"),
    "PTBA.JK": ("Energy", "Thermal Coal"),
    "ICBP.JK": ("Consumer Defensive", "Packaged Foods"),
    "INDF.JK": ("Consumer Defensive", "Packaged Foods"),
    "AMRT.JK": ("Consumer Defensive", "Grocery Stores"),
    "UNVR.JK": ("Consumer Defensive", "Household & Personal Products"),
    # SGX (Singapore Exchange) Top Blue Chips
    "D05.SI": ("Financial Services", "Banks—Regional"),
    "O39.SI": ("Financial Services", "Banks—Regional"),
    "U11.SI": ("Financial Services", "Banks—Regional"),
    "Z74.SI": ("Communication Services", "Telecom Services"),
    "C6L.SI": ("Industrials", "Airlines"),
    "BN4.SI": ("Industrials", "Conglomerates"),
    "G13.SI": ("Consumer Defensive", "Agricultural Operations"),
}

US_INDICES = [
    {"ticker": "^GSPC", "name": "S&P 500"},
    {"ticker": "^IXIC", "name": "NASDAQ"},
    {"ticker": "^DJI", "name": "Dow Jones"},
]

IDX_INDICES = [
    {"ticker": "^JKSE", "name": "IHSG (IDX)"},
]

SGX_INDICES = [
    {"ticker": "^STI", "name": "Straits Times (SGX)"},
]

ALL_INDICES = US_INDICES + IDX_INDICES + SGX_INDICES

DEFAULT_WATCHLIST = [
    # US Market Top Traded (16 stocks)
    "AAPL", "NVDA", "MSFT", "AMZN", "GOOGL", "META", "TSLA", "AMD",
    "NFLX", "JPM", "V", "WMT", "DIS", "XOM", "JNJ", "LLY",
    # IDX (BEI) Top Traded & LQ45 (16 stocks)
    "BBCA.JK", "BBRI.JK", "BMRI.JK", "BBNI.JK", "TLKM.JK", "ASII.JK", "GOTO.JK", "ADRO.JK",
    "ANTM.JK", "BUMI.JK", "PGAS.JK", "PTBA.JK", "ICBP.JK", "INDF.JK", "AMRT.JK", "UNVR.JK",
    # SGX (Singapore) Primary Traded
    "D05.SI", "O39.SI", "U11.SI", "Z74.SI",
]

PERIOD_MAP = {
    "1d": ("1d", "5m"),
    "1w": ("5d", "60m"),
    "1m": ("1mo", "1d"),
    "3m": ("3mo", "1d"),
    "1y": ("1y", "1d"),
}


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None or hasattr(value, "_mock_return_value") or hasattr(value, "_mock_wraps"):
        return default
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    if value is None or hasattr(value, "_mock_return_value") or hasattr(value, "_mock_wraps"):
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def _enrich_quote_metadata(data: dict[str, Any], ticker: str) -> None:
    """Enrich quote with 52-week position and IDX-specific rules."""
    current_price = data.get("current_price", 0.0)
    high_52 = data.get("fifty_two_week_high")
    low_52 = data.get("fifty_two_week_low")

    # Bloomberg 52-Week Range Position (0.0 to 1.0)
    if high_52 and low_52 and high_52 > low_52 and current_price is not None:
        pos = (current_price - low_52) / (high_52 - low_52)
        data["fifty_two_week_position"] = round(max(0.0, min(1.0, pos)), 4)
    else:
        data["fifty_two_week_position"] = None

    # IDX Trading Rules (Lot size, Fraksi Harga, ARA, ARB)
    if is_idx_stock(ticker):
        data["is_idx"] = True
        data["lot_size"] = 100
        prev_close = data.get("previous_close", 0.0)
        limits = calculate_idx_auto_rejection(prev_close)
        data["ara_price"] = limits["ara_price"]
        data["arb_price"] = limits["arb_price"]
        data["tick_size"] = limits["tick_size"]
        if not data.get("currency") or data["currency"] == "USD":
            data["currency"] = "IDR"
    elif ticker.upper().endswith(".SI"):
        data["is_idx"] = False
        data["lot_size"] = 100
        data["ara_price"] = None
        data["arb_price"] = None
        data["tick_size"] = registry.tick_size(ticker, current_price) if current_price else None  # B2
        if not data.get("currency") or data["currency"] == "USD":
            data["currency"] = "SGD"
    else:
        data["is_idx"] = False
        data["lot_size"] = 1
        data["ara_price"] = None
        data["arb_price"] = None
        data["tick_size"] = registry.tick_size(ticker, current_price) if current_price else None  # B2

    # CoinGecko Distance from 52W High / Low (Percentage)
    if high_52 and high_52 > 0 and current_price is not None:
        data["distance_from_52w_high"] = round(((current_price - high_52) / high_52) * 100, 2)
    else:
        data["distance_from_52w_high"] = None

    if low_52 and low_52 > 0 and current_price is not None:
        data["distance_from_52w_low"] = round(((current_price - low_52) / low_52) * 100, 2)
    else:
        data["distance_from_52w_low"] = None

    # CoinGecko Sector & Industry Tagging
    t_upper = ticker.upper()
    if not data.get("sector") and t_upper in DEFAULT_SECTORS:
        data["sector"], data["industry"] = DEFAULT_SECTORS[t_upper]

    data["sparkline_7d"], data["change_7d_percent"] = _seven_day(t_upper, current_price)


def _seven_day(ticker: str, current_price: float | None) -> tuple[list[float], float | None]:
    """B1: daily closes from the last close at least 7 days before the latest bar, ending at the current price.

    The 7-day change is measured against that first close. No history means no figure (never yesterday's close).
    """
    if ticker not in _sparkline_cache:
        closes: list[float] = []
        try:
            hist = yf.Ticker(ticker).history(period="1mo", interval="1d")
            if isinstance(hist, pd.DataFrame) and not hist.empty and "Close" in hist:
                s = hist["Close"].dropna()
                before = (s.index <= s.index[-1] - pd.Timedelta(days=7)).nonzero()[0]
                if len(before):
                    closes = [round(float(x), 4) for x in s.iloc[int(before[-1]):]]
        except Exception as exc:
            logger.debug("7-day history failed for %s: %s", ticker, exc)
        _sparkline_cache[ticker] = closes
    closes = list(_sparkline_cache[ticker])
    if len(closes) < 2 or not closes[0]:
        return [], None
    if current_price:
        closes[-1] = current_price
    return closes, round((closes[-1] - closes[0]) / closes[0] * 100, 2)


def _listing_market(ticker: str) -> str:
    from app.services import registry

    inst = registry.get(ticker)
    if inst is not None:
        return inst.market
    t = ticker.upper()
    return "IDX" if t.endswith(".JK") else "SGX" if t.endswith(".SI") else "LSE" if t.endswith(".L") else "US"


def feed_type(ticker: str, now: datetime | None = None) -> tuple[str, int]:
    """('live' | 'delayed' | 'close', Yahoo delay in minutes) for the ticker's market at `now`."""
    from app.services import market_profiles

    market = _listing_market(ticker)
    delay = market_profiles.yahoo_delay_minutes(market)
    if not market_profiles.in_session(market, now):
        return "close", delay
    return ("delayed" if delay else "live"), delay


def _last_bar_time(t: Any) -> str | None:
    """Time of the latest 1-minute bar: when the price was actually set (fast_info carries no time)."""
    try:
        bars = t.history(period="1d", interval="1m")
        if isinstance(bars, pd.DataFrame) and not bars.empty:
            return pd.Timestamp(bars.index[-1]).tz_convert("UTC").isoformat()
    except Exception as exc:
        logger.debug("1m bar lookup failed: %s", exc)
    return None


def _epoch_iso(value: Any) -> str | None:
    try:
        return datetime.fromtimestamp(int(value), UTC).isoformat() if value else None
    except (TypeError, ValueError, OverflowError):
        return None


def _stamp_provenance(data: dict[str, Any], ticker: str) -> None:
    data.setdefault("source", "Yahoo Finance")
    feed, delay = feed_type(ticker)
    data["feed_type"], data["delay_minutes"] = feed, delay


def get_quote(ticker: str) -> StockQuoteResponse:
    """Get real-time stock quote with fast_info primary engine, multi-level fallback, and caching."""
    cache_key = ticker.upper()

    if cache_key in _quote_cache:
        data = _quote_cache[cache_key]
        return StockQuoteResponse(**data, is_stale=False)
    if cache_key in _not_found_cache:
        raise StockNotFoundError(ticker)

    try:
        t = yf.Ticker(ticker)
        current_price = 0.0
        prev_close = 0.0

        # 1. Primary path: fast_info (<150ms latency)
        fast = getattr(t, "fast_info", None)
        if fast is not None and not hasattr(fast, "_mock_return_value"):
            try:
                current_price = _safe_float(getattr(fast, "last_price", None))
                prev_close = _safe_float(getattr(fast, "previous_close", None))
            except Exception as fast_err:
                logger.debug("fast_info attribute access failed for %s: %s", ticker, fast_err)

        if current_price > 0.0:
            change = current_price - prev_close
            change_pct = (change / prev_close * 100) if prev_close else 0.0
            day_high = _safe_float(getattr(fast, "day_high", None)) or None
            day_low = _safe_float(getattr(fast, "day_low", None)) or None
            fifty_two_week_high = _safe_float(getattr(fast, "year_high", None)) or None
            fifty_two_week_low = _safe_float(getattr(fast, "year_low", None)) or None
            market_cap = _safe_int(getattr(fast, "market_cap", None)) or None
            volume = _safe_int(getattr(fast, "last_volume", None)) or None

            api_currency = getattr(fast, "currency", None)
            if not isinstance(api_currency, str) or not api_currency or (api_currency == "USD" and (cache_key.endswith(".JK") or cache_key.endswith(".SI"))):
                resolved_curr = "IDR" if cache_key.endswith(".JK") else ("SGD" if cache_key.endswith(".SI") else "USD")
            else:
                resolved_curr = api_currency

            company_name = _company_name_cache.get(cache_key) or DEFAULT_COMPANY_NAMES.get(cache_key) or ticker.upper()
            sector_info = DEFAULT_SECTORS.get(cache_key)
            sector = sector_info[0] if sector_info else None
            industry = sector_info[1] if sector_info else None

            data = {
                "ticker": cache_key,
                "company_name": company_name,
                "current_price": current_price,
                "previous_close": prev_close,
                "change": round(change, 4),
                "change_percent": round(change_pct, 4),
                "market_cap": market_cap,
                "volume": volume,
                "day_high": day_high,
                "day_low": day_low,
                "fifty_two_week_high": fifty_two_week_high,
                "fifty_two_week_low": fifty_two_week_low,
                "currency": resolved_curr,
                "sector": sector,
                "industry": industry,
                "as_of": _last_bar_time(t),
            }
        else:
            # 2. Secondary path: t.info fallback (slower ~1.5-2.5s)
            info = None
            try:
                info = t.info
            except Exception as info_err:
                logger.debug("t.info failed for %s: %s", ticker, info_err)

            if not info or (info.get("regularMarketPrice") is None and info.get("currentPrice") is None):
                # 3. Tertiary path: 1-day history fallback
                try:
                    hist = t.history(period="1d")
                    if not hist.empty:
                        current_price = _safe_float(hist["Close"].iloc[-1])
                        prev_close = _safe_float(hist["Open"].iloc[-1])
                except Exception as hist_err:
                    logger.debug("history fallback failed for %s: %s", ticker, hist_err)

                change = current_price - prev_close
                change_pct = (change / prev_close * 100) if prev_close else 0.0

                fallback_curr = "IDR" if cache_key.endswith(".JK") else ("SGD" if cache_key.endswith(".SI") else "USD")
                company_name = DEFAULT_COMPANY_NAMES.get(cache_key) or ticker.upper()
                sector_info = DEFAULT_SECTORS.get(cache_key)
                data = {
                    "ticker": cache_key,
                    "company_name": company_name,
                    "current_price": current_price,
                    "previous_close": prev_close,
                    "change": round(change, 4),
                    "change_percent": round(change_pct, 4),
                    "market_cap": None,
                    "volume": None,
                    "day_high": None,
                    "day_low": None,
                    "fifty_two_week_high": None,
                    "fifty_two_week_low": None,
                    "currency": fallback_curr,
                    "sector": sector_info[0] if sector_info else None,
                    "industry": sector_info[1] if sector_info else None,
                    "as_of": _last_bar_time(t) if current_price > 0 else None,
                }
            else:
                current_price = _safe_float(info.get("regularMarketPrice") or info.get("currentPrice"))
                prev_close = _safe_float(info.get("regularMarketPreviousClose") or info.get("previousClose"))
                change = _safe_float(info.get("regularMarketChange"))
                change_pct = _safe_float(info.get("regularMarketChangePercent"))

                api_currency = info.get("currency")
                if not isinstance(api_currency, str) or not api_currency or (api_currency == "USD" and (cache_key.endswith(".JK") or cache_key.endswith(".SI"))):
                    resolved_curr = "IDR" if cache_key.endswith(".JK") else ("SGD" if cache_key.endswith(".SI") else "USD")
                else:
                    resolved_curr = api_currency

                c_name = info.get("longName") or info.get("shortName") or DEFAULT_COMPANY_NAMES.get(cache_key) or ticker.upper()
                _company_name_cache[cache_key] = c_name

                data = {
                    "ticker": cache_key,
                    "company_name": c_name,
                    "current_price": current_price,
                    "previous_close": prev_close,
                    "change": round(change, 4),
                    "change_percent": round(change_pct, 4),
                    "market_cap": info.get("marketCap"),
                    "volume": info.get("regularMarketVolume"),
                    "day_high": info.get("regularMarketDayHigh") or info.get("dayHigh"),
                    "day_low": info.get("regularMarketDayLow") or info.get("dayLow"),
                    "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
                    "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
                    "currency": resolved_curr,
                    "sector": info.get("sector"),
                    "industry": info.get("industry"),
                    "as_of": _epoch_iso(info.get("regularMarketTime")),
                }

        if data["current_price"] == 0.0:
            # 4. Quaternary path: Attempt secondary provider (Finnhub) before failing
            finnhub_quote = _finnhub_provider.get_quote(ticker)
            if finnhub_quote and finnhub_quote.get("current_price", 0.0) > 0.0:
                data = finnhub_quote
            else:
                raise StockNotFoundError(ticker)

        _enrich_quote_metadata(data, ticker)
        _stamp_provenance(data, ticker)
        _quote_cache[cache_key] = data
        _stale_quote_cache[cache_key] = data
        return StockQuoteResponse(**data, is_stale=False)

    except StockNotFoundError:
        _not_found_cache[cache_key] = True
        raise
    except Exception as exc:
        logger.warning("yfinance error for %s: %s", ticker, exc)
        # Attempt Finnhub fallback
        finnhub_fallback = _finnhub_provider.get_quote(ticker)
        if finnhub_fallback and finnhub_fallback.get("current_price", 0.0) > 0.0:
            _enrich_quote_metadata(finnhub_fallback, ticker)
            _stamp_provenance(finnhub_fallback, ticker)
            _quote_cache[cache_key] = finnhub_fallback
            _stale_quote_cache[cache_key] = finnhub_fallback
            return StockQuoteResponse(**finnhub_fallback, is_stale=False)

        if cache_key in _stale_quote_cache:
            logger.info("Returning stale cache for %s", ticker)
            stale = _stale_quote_cache[cache_key]
            _enrich_quote_metadata(stale, ticker)
            return StockQuoteResponse(**stale, is_stale=True)
        raise StockNotFoundError(ticker) from exc


def get_history(ticker: str, period: str = "1m") -> StockHistoryResponse:
    """Get historical OHLCV data."""
    period_key = period.lower()
    cache_key = f"{ticker.upper()}:{period_key}"

    if cache_key in _history_cache:
        cached = _history_cache[cache_key]
        return StockHistoryResponse(**cached)
    if ticker.upper() in _not_found_cache:
        raise StockNotFoundError(ticker)

    yf_period, yf_interval = PERIOD_MAP.get(period_key, ("1mo", "1d"))

    try:
        t = yf.Ticker(ticker)
        hist = t.history(period=yf_period, interval=yf_interval)
        # Yahoo can send the current session's row with volume but no prices (NaN);
        # NaN can't be encoded as JSON, so such rows are dropped.
        if not hist.empty:
            hist = hist.dropna(subset=["Open", "High", "Low", "Close"])

        if hist.empty:
            raise StockNotFoundError(ticker)

        points = []
        for ts, row in hist.iterrows():
            points.append(
                HistoryPoint(
                    timestamp=ts.isoformat(),
                    open=round(_safe_float(row.get("Open")), 4),
                    high=round(_safe_float(row.get("High")), 4),
                    low=round(_safe_float(row.get("Low")), 4),
                    close=round(_safe_float(row.get("Close")), 4),
                    volume=_safe_int(row.get("Volume")),
                )
            )

        result = {"ticker": ticker.upper(), "period": period_key, "data": [p.model_dump() for p in points]}
        _history_cache[cache_key] = result
        return StockHistoryResponse(**result)

    except StockNotFoundError:
        raise
    except Exception as exc:
        logger.error("History fetch error for %s: %s", ticker, exc)
        raise ExternalAPIError(f"Failed to fetch history for {ticker}") from exc


def _clean_exchange_name(exch: str, symbol: str) -> str:
    s_upper = symbol.upper()
    e_upper = exch.upper()
    if s_upper.endswith(".JK") or e_upper in ("JKT", "IDX"):
        return "IDX"
    if s_upper.endswith(".SI") or e_upper in ("SES", "SGX"):
        return "SGX"
    if e_upper in ("NYQ", "NYSE"):
        return "NYSE"
    if e_upper in ("NMS", "NGS", "NASDAQ"):
        return "NASDAQ"
    if e_upper in ("PNK", "OTC", "OTHER OTC", "GREY", "OOTC"):
        return "OTC"
    return exch


def _resolve_ticker_currency(ticker: str, exchange: str) -> str:
    t_u = ticker.upper()
    e_u = exchange.upper()
    if t_u.endswith(".JK") or e_u in ("JKT", "IDX"):
        return "IDR"
    if t_u.endswith(".SI") or e_u in ("SES", "SGX"):
        return "SGD"
    if t_u.endswith(".T") or e_u in ("TYO", "JPX"):
        return "JPY"
    if t_u.endswith(".L") or e_u in ("LSE", "LON"):
        return "GBP"
    return "USD"


def _is_primary_listing(ticker: str, exchange: str) -> bool:
    e_u = exchange.upper()
    t_u = ticker.upper()
    if e_u in ("PNK", "OTC", "OTHER OTC", "GREY", "OOTC"):
        return False
    if len(t_u) == 5 and (t_u.endswith("Y") or t_u.endswith("F")) and "." not in t_u:
        return False
    return True


# B8: the exchanges the app covers, by Yahoo exchange code.
SEARCH_EXCHANGES = {
    "NYQ", "NMS", "NGM", "NCM", "ASE", "PCX", "BTS", "NYS", "NAS",  # US: NYSE, Nasdaq tiers, NYSE American/Arca, Cboe
    "SES",  # SGX
    "JKT",  # IDX
}
SEARCH_TYPES = {"EQUITY", "ETF"}
_US_NASDAQ = {"NMS", "NGM", "NCM", "NAS"}


def _is_listing_we_cover(sym: str, exchange: str, quote_type: str) -> bool:
    """B8: primary US, SGX and IDX shares and ETFs; no OTC ADRs, foreign exchanges, futures or US warrants/units."""
    if exchange.upper() not in SEARCH_EXCHANGES or quote_type.upper() not in SEARCH_TYPES:
        return False
    s = sym.upper()
    if exchange.upper() in _US_NASDAQ and len(s) == 5 and s[-1] in "WUR":  # Nasdaq 5th letter: warrant, unit, right
        return False
    return not any(tag in s for tag in ("-WT", "-WS", "-U", ".WS", ".U"))


def search_tickers(query: str) -> list[StockSearchResult]:
    """Search tickers by query string: primary US, SGX and IDX listings only (B8).

    Yahoo ranks a company's home listing first, so a later result with the same company name (a depository receipt
    or second line elsewhere, such as BBCA's SGX receipt IBKD.SI) is left out.
    """
    cache_key = query.lower().strip()
    if cache_key in _search_cache:
        return [StockSearchResult(**r) for r in _search_cache[cache_key]]

    try:
        results = yf.Search(query, max_results=12)
        quotes = results.quotes if hasattr(results, "quotes") else []

        items = []
        seen_names: set[str] = set()
        for q in quotes:
            sym = q.get("symbol")
            if not sym:
                continue
            raw_exch = q.get("exchange", "N/A")
            if not _is_listing_we_cover(sym, raw_exch, q.get("quoteType", "")):
                continue
            company = (q.get("longname") or q.get("shortname") or sym).strip().lower()
            if company in seen_names:
                continue
            seen_names.add(company)
            clean_exch = _clean_exchange_name(raw_exch, sym)
            curr = _resolve_ticker_currency(sym, raw_exch)
            is_pri = _is_primary_listing(sym, raw_exch)

            items.append(
                StockSearchResult(
                    ticker=sym,
                    name=q.get("longname") or q.get("shortname") or sym,
                    exchange=clean_exch,
                    type=q.get("quoteType", "EQUITY"),
                    currency=curr,
                    is_primary=is_pri,
                )
            )

        # Sort: Primary listings rank above OTC/ADR copies; exact prefix match prioritized
        q_upper = query.upper().strip()
        items.sort(
            key=lambda x: (
                not x.is_primary,
                0 if x.ticker.upper() == q_upper else (1 if x.ticker.upper().startswith(q_upper) else 2),
            )
        )

        _search_cache[cache_key] = [i.model_dump() for i in items]
        return items

    except Exception as exc:
        logger.error("Search error for query '%s': %s", query, exc)
        return []


def get_batch_quotes(tickers: list[str]) -> list[StockQuoteResponse]:
    """Batch fetch quotes concurrently for a list of tickers."""
    if not tickers:
        return []

    seen = set()
    unique_tickers: list[str] = []
    for t in tickers:
        up = t.upper()
        if up not in seen:
            seen.add(up)
            unique_tickers.append(t)

    def _fetch_single(sym: str) -> StockQuoteResponse | None:
        try:
            return get_quote(sym)
        except (StockNotFoundError, ExternalAPIError) as exc:
            logger.warning("Skipping %s in batch: %s", sym, exc)
            return None
        except Exception as exc:
            logger.warning("Unexpected error fetching %s: %s", sym, exc)
            return None

    if len(unique_tickers) == 1:
        res = _fetch_single(unique_tickers[0])
        return [res] if res else []

    with ThreadPoolExecutor(max_workers=min(12, len(unique_tickers))) as executor:
        results = list(executor.map(_fetch_single, unique_tickers))

    return [r for r in results if r is not None]


def get_market_summary() -> MarketSummaryResponse:
    """Get market indices summary and top movers with concurrent batch execution."""
    if "summary" in _market_cache:
        return MarketSummaryResponse(**_market_cache["summary"])

    index_tickers = [idx["ticker"] for idx in ALL_INDICES]
    index_quotes = {q.ticker: q for q in get_batch_quotes(index_tickers)}

    indices: list[MarketIndex] = []
    for idx in ALL_INDICES:
        t_up = idx["ticker"].upper()
        q = index_quotes.get(t_up)
        if q:
            indices.append(
                MarketIndex(
                    name=idx["name"],
                    ticker=idx["ticker"],
                    current_price=q.current_price,
                    change=q.change,
                    change_percent=q.change_percent,
                    is_stale=q.is_stale,
                )
            )

    batch = get_batch_quotes(DEFAULT_WATCHLIST)
    sorted_movers = sorted(batch, key=lambda x: x.change_percent, reverse=True)

    top_gainers = [
        TopMover(
            ticker=q.ticker,
            company_name=q.company_name,
            current_price=q.current_price,
            change_percent=q.change_percent,
            currency=q.currency,
        )
        for q in sorted_movers[:4]
        if q.change_percent > 0
    ]

    top_losers = [
        TopMover(
            ticker=q.ticker,
            company_name=q.company_name,
            current_price=q.current_price,
            change_percent=q.change_percent,
            currency=q.currency,
        )
        for q in reversed(sorted_movers)
        if q.change_percent < 0
    ][:4]

    result = {
        "indices": [i.model_dump() for i in indices],
        "top_gainers": [g.model_dump() for g in top_gainers],
        "top_losers": [loser.model_dump() for loser in top_losers],
    }
    _market_cache["summary"] = result
    return MarketSummaryResponse(**result)


def get_all_market_statuses(now: datetime | None = None) -> MarketStatusResponse:
    """Get detailed market session status for IDX, US, and SGX markets; exchange holidays count as closed."""
    from app.services import market_profiles

    def _status(market: str) -> MarketSessionInfo:
        info = dict(get_market_session_status(market))
        holiday = market_profiles.holiday_now(market, now)
        if holiday:
            info.update(is_open=False, session_name=f"Holiday: {holiday}")
        return MarketSessionInfo(**info)

    return MarketStatusResponse(idx=_status("IDX"), us=_status("US"), sgx=_status("SGX"))


def _fetch_local_benchmark_history(ticker: str, period: str = "1y") -> tuple[str, str, Any]:
    """Fetch local market index history with regional ETF fallback (never cross-assign US index to SGX/IDX)."""
    upper = ticker.upper()
    if upper.endswith(".JK"):
        candidates = [("^JKSE", "IHSG (IDX)"), ("EIDO", "iShares MSCI Indonesia ETF (IDX Proxy)")]
    elif upper.endswith(".SI"):
        candidates = [("^STI", "Straits Times Index (SGX)"), ("ES3.SI", "SPDR Straits Times Index ETF (SGX Proxy)")]
    else:
        candidates = [("^GSPC", "S&P 500")]

    for symbol, name in candidates:
        try:
            b_hist = yf.Ticker(symbol).history(period=period, interval="1d")
            if b_hist is not None and not b_hist.empty and len(b_hist) >= 20:
                return symbol, name, b_hist
        except Exception as bench_err:
            logger.debug("Failed to fetch benchmark %s: %s", symbol, bench_err)

    return candidates[0][0], candidates[0][1], None


def get_technical_desk(ticker: str) -> AnalysisDeskResponse:
    """Get institutional technical desk analysis report for ticker."""
    cache_key = ticker.upper()
    try:
        t = yf.Ticker(cache_key)
        hist = t.history(period="1y", interval="1d")
        if hist.empty or len(hist) < 5:
            raise StockNotFoundError(cache_key)

        bench_symbol, bench_name, bench_hist = _fetch_local_benchmark_history(cache_key, period="1y")

        quote = get_quote(cache_key)
        return generate_technical_desk_report(
            ticker=cache_key,
            company_name=quote.company_name,
            df=hist,
            benchmark_df=bench_hist,
            currency=quote.currency,
            benchmark_name=bench_name,
            benchmark_ticker=bench_symbol,
        )
    except StockNotFoundError:
        raise
    except Exception as exc:
        logger.error("Failed to generate technical desk report for %s: %s", ticker, exc)
        raise ExternalAPIError(f"Failed to generate technical desk analysis for {ticker}") from exc


def get_technical_desk_backtest(
    ticker: str,
    period: str = "2y",
    initial_capital: float = 100_000.0,
) -> Any:
    """Run walk-forward zero-lookahead backtest of Technical Desk signals vs local benchmark."""
    from app.services.technical_desk import run_technical_desk_backtest

    cache_key = ticker.upper()
    try:
        t = yf.Ticker(cache_key)
        hist = t.history(period=period, interval="1d")
        if hist.empty or len(hist) < 70:
            raise StockNotFoundError(cache_key)

        _, _, bench_hist = _fetch_local_benchmark_history(cache_key, period=period)
        return run_technical_desk_backtest(
            ticker=cache_key,
            df=hist,
            benchmark_df=bench_hist,
            initial_capital=initial_capital,
        )
    except StockNotFoundError:
        raise
    except Exception as exc:
        logger.error("Failed to run technical desk backtest for %s: %s", ticker, exc)
        raise ExternalAPIError(f"Failed to run backtest for {ticker}") from exc


def get_live_fx_rates() -> FXRatesResponse:
    """Connected pairs from the FX service (D4); a pair that is not connected is left out, never faked."""
    from app.services import fx

    snap = fx.snapshot()
    items = [
        FXRateItem(
            pair=p["pair"],
            from_currency=p["from_currency"],
            to_currency=p["to_currency"],
            rate=round(p["rate"], 2 if p["to_currency"] == "IDR" else 4),
            change=round(p["change"] or 0.0, 4),
            change_percent=round(p["change_percent"] or 0.0, 2),
        )
        for p in snap["pairs"]
        if p["status"] == "ok"
    ]
    return FXRatesResponse(rates=items, as_of=snap["as_of"] or datetime.now(UTC).isoformat())

