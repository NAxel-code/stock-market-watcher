"""Per-market movers, sector performance and screener built from live batch quotes of each universe."""

from collections import defaultdict
from datetime import UTC, datetime
from threading import Lock

from cachetools import TTLCache

from app.models.schemas import (
    LayerStockRow,
    MoversResponse,
    ScreenerResponse,
    SectorRow,
    SectorsResponse,
    StockQuoteResponse,
)
from app.services import fx
from app.services import yahoo_finance as yf_service
from app.services.fx import FXUnavailable
from app.services.market_universe import MarketParam, items_for, market_of

# One fetch of a universe costs 5-11 s, and Movers, Sectors and the screener all need the same rows.
_rows_cache: TTLCache[str, tuple[list[LayerStockRow], int, str]] = TTLCache(maxsize=4, ttl=300)
_rows_locks: dict[str, Lock] = defaultdict(Lock)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def get_layer_rows(market: MarketParam) -> tuple[list[LayerStockRow], int, str]:
    """Quotes for a market universe as rows, kept for 5 minutes; returns (rows, universe size, when fetched)."""
    with _rows_locks[market]:
        cached = _rows_cache.get(market)
        if cached is None:
            fetched_at = _now()
            rows, size = _fetch_layer_rows(market)
            cached = rows, size, fetched_at
            if len(rows) >= 0.9 * size:  # a fetch Yahoo mostly refused is tried again by the next request
                _rows_cache[market] = cached
        return cached


def _fetch_layer_rows(market: MarketParam) -> tuple[list[LayerStockRow], int]:
    items = items_for(market)
    meta = {item.ticker: item for item in items}
    quotes: list[StockQuoteResponse] = yf_service.get_batch_quotes(list(meta))
    rows: list[LayerStockRow] = []
    for q in quotes:
        item = meta.get(q.ticker.upper())
        listing = market_of(q.ticker)
        if item is None or listing is None:
            continue
        rows.append(
            LayerStockRow(
                ticker=item.ticker,
                name=item.name,
                market=listing,
                sector=item.sector,
                currency=q.currency,
                price=q.current_price,
                change_percent=q.change_percent,
                volume=q.volume,
                market_cap=q.market_cap,
                distance_from_52w_high=q.distance_from_52w_high,
                fifty_two_week_position=q.fifty_two_week_position,
            )
        )
    return rows, len(items)


def get_movers(market: MarketParam, limit: int = 8) -> MoversResponse:
    rows, size, as_of = get_layer_rows(market)
    by_change = sorted(rows, key=lambda r: r.change_percent, reverse=True)
    return MoversResponse(
        market=market,
        as_of=as_of,
        universe_size=size,
        gainers=[r for r in by_change if r.change_percent > 0][:limit],
        losers=[r for r in reversed(by_change) if r.change_percent < 0][:limit],
        most_active=sorted(rows, key=lambda r: r.volume or 0, reverse=True)[:limit],
    )


def _usd_cap(r: LayerStockRow) -> float | None:
    """Market cap in USD, so names quoted in different currencies (H78 in USD on SGX) weigh fairly."""
    if not r.market_cap or r.market_cap <= 0:
        return None
    try:
        return r.market_cap * fx.rate(r.currency, "USD")["rate"]
    except (ValueError, FXUnavailable):
        return None


def _cap_weighted(members: list[LayerStockRow], caps: dict[str, float | None]) -> float | None:
    """B7: the sector's move weighted by market cap; names without a cap are left out; None if none has one."""
    weighed = [(m.change_percent, caps[m.ticker]) for m in members if caps.get(m.ticker)]
    total = sum(c for _, c in weighed)
    return round(sum(ch * c for ch, c in weighed) / total, 2) if total > 0 else None


def get_sectors(market: MarketParam) -> SectorsResponse:
    rows, _, as_of = get_layer_rows(market)
    grouped: dict[str, list[LayerStockRow]] = defaultdict(list)
    for r in rows:
        grouped[r.sector].append(r)

    caps = {r.ticker: _usd_cap(r) for r in rows}
    sectors: list[SectorRow] = []
    for sector, members in grouped.items():
        per_market: dict[str, list[LayerStockRow]] = defaultdict(list)
        for m in members:
            per_market[m.market].append(m)
        by_market = {mk: v for mk, v in ((mk, _cap_weighted(ms, caps)) for mk, ms in per_market.items()) if v is not None}
        ranked = sorted(members, key=lambda r: r.change_percent)
        sectors.append(
            SectorRow(
                sector=sector,
                avg_change_percent=_cap_weighted(members, caps),
                count=len(members),
                best=ranked[-1].ticker,
                worst=ranked[0].ticker,
                by_market=by_market,
            )
        )
    sectors.sort(key=lambda s: (s.avg_change_percent is not None, s.avg_change_percent or 0.0), reverse=True)
    return SectorsResponse(market=market, as_of=as_of, sectors=sectors)


def get_screener(
    market: MarketParam,
    max_from_high: float | None = None,
    min_change: float | None = None,
    sector: str | None = None,
) -> ScreenerResponse:
    """Filter the universe. `max_from_high` is a negative % (e.g. -20 = at least 20% below the 52w high)."""
    rows, size, as_of = get_layer_rows(market)

    def keep(r: LayerStockRow) -> bool:
        if max_from_high is not None and (r.distance_from_52w_high is None or r.distance_from_52w_high > max_from_high):
            return False
        if min_change is not None and r.change_percent < min_change:
            return False
        if sector and r.sector.lower() != sector.lower():
            return False
        return True

    matched = sorted(
        (r for r in rows if keep(r)),
        key=lambda r: r.distance_from_52w_high if r.distance_from_52w_high is not None else 0.0,
    )
    return ScreenerResponse(
        market=market,
        as_of=as_of,
        universe_size=size,
        filters={"max_from_high": max_from_high, "min_change": min_change, "sector": sector},
        rows=matched,
    )
