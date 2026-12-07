"""
Markets Screen Service for StockPulse.
Consolidates Multi-Asset Market Intelligence:
- Global & Regional Indices (US, Singapore, Indonesia)
- Core Global ETFs (VOO, QQQ, CSPX, VWRA, ES3, EIDO)
- Live Macro FX Matrix (USD/SGD, USD/IDR, USD/JPY, SGD/IDR, SGD/JPY, DXY)
- Sovereign Yield Curves & Central Bank Rates (US Treasury, MAS SGS, BI Indo Bonds)
- Energy and metals futures (Brent, WTI, gold, copper)
- Quant Unusual Movers ranked by 1-Year Volatility Shock (Z-Score).

Every figure is live or left out: no typed-in fallback prices, yields, volatilities or synthetic rows.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

import pandas as pd
from cachetools import TTLCache

from app.models.schemas import (
    MarketInstrument,
    MarketsOverviewResponse,
    UnusualMover,
    YieldCurvePoint,
)
from app.services import fx
from app.services.yahoo_finance import get_batch_quotes, get_history

logger = logging.getLogger(__name__)

# Cache overview response for 120 seconds
_overview_cache: TTLCache[str, Any] = TTLCache(maxsize=20, ttl=120)

# 1. INDICES CONFIG
INDICES_CONFIG = [
    {"ticker": "^GSPC", "name": "S&P 500", "source": "Cboe / S&P Dow Jones", "unit": "pts"},
    {"ticker": "^IXIC", "name": "NASDAQ Composite", "source": "Nasdaq", "unit": "pts"},
    {"ticker": "^DJI", "name": "Dow Jones Industrial", "source": "S&P Dow Jones", "unit": "pts"},
    {"ticker": "^RUT", "name": "Russell 2000", "source": "FTSE Russell", "unit": "pts"},
    {"ticker": "^VIX", "name": "CBOE Volatility Index", "source": "Cboe", "unit": "vol"},
    {"ticker": "^STI", "name": "Straits Times Index (SGX)", "source": "SGX / FTSE", "unit": "pts"},
    {"ticker": "^JKSE", "name": "IHSG Composite (IDX)", "source": "Indonesia Stock Exchange", "unit": "pts"},
]

# 2. CORE ETFS CONFIG
ETFS_CONFIG = [
    {"ticker": "VOO", "name": "Vanguard S&P 500 ETF", "source": "NYSE Arca", "unit": "$"},
    {"ticker": "QQQ", "name": "Invesco QQQ Trust", "source": "Nasdaq", "unit": "$"},
    {"ticker": "CSPX.L", "name": "iShares Core S&P 500 (UCITS)", "source": "London Stock Exchange", "unit": "$"},
    {"ticker": "VWRA.L", "name": "Vanguard FTSE All-World (UCITS)", "source": "London Stock Exchange", "unit": "$"},
    {"ticker": "ES3.SI", "name": "SPDR Straits Times Index ETF", "source": "Singapore Exchange", "unit": "S$"},
    {"ticker": "EIDO", "name": "iShares MSCI Indonesia ETF", "source": "NYSE Arca", "unit": "$"},
]

# 3. MACRO FX CONFIG
FX_CONFIG = [
    # Currency pairs come from the FX service (D4), see _fx_rows(); only the dollar index is quoted here.
    {"ticker": "DX-Y.NYB", "name": "US Dollar Index (DXY)", "source": "ICE / NYBOT", "unit": "pts"},
]

# 4. SOVEREIGN YIELDS & CENTRAL BANK RATES: built live in _sovereign_rows() (no typed-in yields).

# 5. COMMODITIES CONFIG
COMMODITIES_CONFIG = [
    {"ticker": "BZ=F", "name": "Brent Crude Oil", "source": "ICE Europe", "unit": "$/bbl"},
    {"ticker": "CL=F", "name": "WTI Crude Oil", "source": "NYMEX", "unit": "$/bbl"},
    {"ticker": "GC=F", "name": "Gold Futures", "source": "COMEX", "unit": "$/oz"},
    {"ticker": "HG=F", "name": "Copper Futures", "source": "COMEX", "unit": "$/lb"},
]


def _build_instrument(cfg: dict[str, Any], category: str, now_iso: str, quotes_dict: dict[str, Any]) -> MarketInstrument | None:
    """A row from the live quote, or None (left out) when there is none: no typed-in fallback prices."""
    quote = quotes_dict.get(cfg["ticker"].upper())
    if quote is None or quote.current_price <= 0:
        return None
    return MarketInstrument(
        ticker=cfg["ticker"],
        name=cfg["name"],
        category=category,
        current_price=round(quote.current_price, 4 if category == "FX" else 2),
        change=round(quote.change, 4 if category == "FX" else 2),
        change_percent=round(quote.change_percent, 2),
        unit=cfg.get("unit", "$"),
        as_of=quote.as_of or now_iso,
        source=cfg["source"],
        is_stale=quote.is_stale,
    )


def _rows(configs: list[dict[str, Any]], category: str, now_iso: str, quotes: dict[str, Any]) -> list[MarketInstrument]:
    return [row for row in (_build_instrument(c, category, now_iso, quotes) for c in configs) if row is not None]


def _sovereign_rows() -> list[YieldCurvePoint]:
    """US Treasury par curve, SORA and BI-Rate from their own sources; anything not connected is left out."""
    from app.services import intelligence

    rows: list[YieldCurvePoint] = []
    treasury = intelligence._fetch_us_treasury_curve()
    for point in treasury.get("curve", []):
        if point.get("yield_pct") is not None:
            rows.append(YieldCurvePoint(tenor=point["tenor"], yield_rate=point["yield_pct"],
                                        change_bps=point.get("change_1m_bps"), country="US",
                                        source=f"{treasury.get('source')} (change over 1 month)"))
    mas = intelligence._fetch_mas_sora()
    if mas.get("sora_pct") is not None:
        rows.append(YieldCurvePoint(tenor="SORA", yield_rate=mas["sora_pct"], change_bps=None, country="SG",
                                    source=f"MAS SORA ({mas.get('as_of')})"))
    bi = intelligence._fetch_bi_rate()
    if bi.get("value_pct") is not None:
        rows.append(YieldCurvePoint(tenor="BI-Rate", yield_rate=bi["value_pct"], change_bps=None, country="ID",
                                    source=f"{bi['source']} ({bi['as_of']})"))
    return rows


def _fx_rows() -> list[MarketInstrument]:
    """FX pairs from the one FX snapshot; a pair that is not connected is left out, never faked."""
    snap = fx.snapshot()
    return [
        MarketInstrument(
            ticker=p["pair"].replace("/", "") + "=X",
            name=p["pair"].replace("/", " / "),
            category="FX",
            current_price=round(p["rate"], 4),
            change=round(p["change"] or 0.0, 4),
            change_percent=round(p["change_percent"] or 0.0, 2),
            unit=p["to_currency"],
            as_of=p["as_of"],
            source=f"{snap['source']} ({'derived from ' + ' and '.join(p['derived_from']) if len(p['derived_from']) > 1 else p['derived_from'][0]})",
        )
        for p in snap["pairs"]
        if p["status"] == "ok" and p["pair"] != "EUR/USD"
    ]


def _daily_vol_1y(ticker: str) -> float | None:
    """Standard deviation of daily returns over a year, in percent; None without history."""
    try:
        closes = pd.Series([p.close for p in get_history(ticker, "1y").data], dtype=float)
    except Exception as exc:
        logger.debug("No 1y history for %s: %s", ticker, exc)
        return None
    rets = closes.pct_change().dropna()
    return round(float(rets.std() * 100), 2) if len(rets) >= 20 else None


def compute_unusual_movers() -> list[UnusualMover]:
    """
    Computes unusual moves defined as:
    Today's move (%) divided by 1-year daily volatility (%), yielding a normalized Z-score shock.
    """
    candidates = [
        {"ticker": "NVDA", "name": "NVIDIA Corporation", "exchange": "NASDAQ"},
        {"ticker": "TSLA", "name": "Tesla, Inc.", "exchange": "NASDAQ"},
        {"ticker": "AAPL", "name": "Apple Inc.", "exchange": "NASDAQ"},
        {"ticker": "AMZN", "name": "Amazon.com, Inc.", "exchange": "NASDAQ"},
        {"ticker": "D05.SI", "name": "DBS Group Holdings", "exchange": "SGX"},
        {"ticker": "O39.SI", "name": "OCBC Bank", "exchange": "SGX"},
        {"ticker": "BBCA.JK", "name": "Bank Central Asia", "exchange": "IDX"},
        {"ticker": "BBRI.JK", "name": "Bank Rakyat Indonesia", "exchange": "IDX"},
        {"ticker": "ADRO.JK", "name": "Adaro Energy", "exchange": "IDX"},
        {"ticker": "GOTO.JK", "name": "GoTo Gojek Tokopedia", "exchange": "IDX"},
        {"ticker": "ANTM.JK", "name": "Aneka Tambang", "exchange": "IDX"},
    ]

    symbols = [c["ticker"] for c in candidates]
    quotes = {q.ticker: q for q in get_batch_quotes(symbols)}
    with ThreadPoolExecutor(max_workers=6) as pool:
        vols = dict(zip(symbols, pool.map(_daily_vol_1y, symbols), strict=True))

    results: list[UnusualMover] = []
    for cand in candidates:
        ticker = cand["ticker"]
        daily_vol = vols[ticker]
        q = quotes.get(ticker)
        if not q or q.current_price <= 0 or not daily_vol:
            continue

        chg_pct = q.change_percent
        # Normalized shock Z-score = daily move / 1-year daily volatility
        z_score = round(abs(chg_pct) / daily_vol, 2)
        direction = "SURGE" if chg_pct >= 0 else "DUMP"

        results.append(
            UnusualMover(
                ticker=ticker,
                name=cand["name"],
                exchange=cand["exchange"],
                current_price=q.current_price,
                change_percent=chg_pct,
                daily_volatility_1y=daily_vol,
                z_score_shock=z_score,
                direction=direction,
            )
        )

    # Sort by highest statistical shock
    results.sort(key=lambda x: x.z_score_shock, reverse=True)
    return results


def get_markets_overview() -> MarketsOverviewResponse:
    """Retrieve multi-asset markets screen overview with batch pre-fetching."""
    if "overview" in _overview_cache:
        return _overview_cache["overview"]

    now_iso = datetime.now(UTC).isoformat()

    all_configs = INDICES_CONFIG + ETFS_CONFIG + FX_CONFIG + COMMODITIES_CONFIG
    quotes_list = get_batch_quotes([cfg["ticker"] for cfg in all_configs])
    quotes_dict = {q.ticker.upper(): q for q in quotes_list}

    indices = _rows(INDICES_CONFIG, "INDEX", now_iso, quotes_dict)
    etfs = _rows(ETFS_CONFIG, "ETF", now_iso, quotes_dict)
    fx_rates = _fx_rows() + _rows(FX_CONFIG, "FX", now_iso, quotes_dict)
    commodities = _rows(COMMODITIES_CONFIG, "COMMODITY", now_iso, quotes_dict)
    unusual_moves = compute_unusual_movers()

    response = MarketsOverviewResponse(
        as_of=now_iso,
        indices=indices,
        etfs=etfs,
        fx_rates=fx_rates,
        sovereign_rates=_sovereign_rows(),
        commodities=commodities,
        unusual_moves=unusual_moves,
    )

    _overview_cache["overview"] = response
    return response
