"""Per-market movers, sector performance and screener built from live batch quotes of each universe."""

from collections import defaultdict
from datetime import UTC, datetime

from app.models.schemas import (
    LayerStockRow,
    MoversResponse,
    ScreenerResponse,
    SectorRow,
    SectorsResponse,
    StockQuoteResponse,
)
from app.services import yahoo_finance as yf_service
from app.services.market_universe import MarketParam, items_for, market_of


def _now() -> str:
    return datetime.now(UTC).isoformat()


def get_layer_rows(market: MarketParam) -> tuple[list[LayerStockRow], int]:
    """Live quotes for a market universe as rows; returns (rows, universe size)."""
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
    rows, size = get_layer_rows(market)
    by_change = sorted(rows, key=lambda r: r.change_percent, reverse=True)
    return MoversResponse(
        market=market,
        as_of=_now(),
        universe_size=size,
        gainers=[r for r in by_change if r.change_percent > 0][:limit],
        losers=[r for r in reversed(by_change) if r.change_percent < 0][:limit],
        most_active=sorted(rows, key=lambda r: r.volume or 0, reverse=True)[:limit],
    )


def get_sectors(market: MarketParam) -> SectorsResponse:
    rows, _ = get_layer_rows(market)
    grouped: dict[str, list[LayerStockRow]] = defaultdict(list)
    for r in rows:
        grouped[r.sector].append(r)

    sectors: list[SectorRow] = []
    for sector, members in grouped.items():
        per_market: dict[str, list[float]] = defaultdict(list)
        for m in members:
            per_market[m.market].append(m.change_percent)
        ranked = sorted(members, key=lambda r: r.change_percent)
        sectors.append(
            SectorRow(
                sector=sector,
                avg_change_percent=round(sum(m.change_percent for m in members) / len(members), 2),
                count=len(members),
                best=ranked[-1].ticker,
                worst=ranked[0].ticker,
                by_market={mk: round(sum(v) / len(v), 2) for mk, v in per_market.items()},
            )
        )
    sectors.sort(key=lambda s: s.avg_change_percent, reverse=True)
    return SectorsResponse(market=market, as_of=_now(), sectors=sectors)


def get_screener(
    market: MarketParam,
    max_from_high: float | None = None,
    min_change: float | None = None,
    sector: str | None = None,
) -> ScreenerResponse:
    """Filter the universe. `max_from_high` is a negative % (e.g. -20 = at least 20% below the 52w high)."""
    rows, size = get_layer_rows(market)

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
        as_of=_now(),
        universe_size=size,
        filters={"max_from_high": max_from_high, "min_change": min_change, "sector": sector},
        rows=matched,
    )
