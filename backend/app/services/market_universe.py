"""Per-market stock universes (US · SGX · IDX) shared by movers, map, sectors, screener and calendar.

GLOBAL is always the union of the three markets.
"""

from typing import Literal, NamedTuple

from fastapi import HTTPException

from app.services import registry

Market = Literal["US", "SGX", "IDX"]
MarketParam = Literal["GLOBAL", "US", "SGX", "IDX"]

MARKETS: tuple[Market, ...] = ("US", "SGX", "IDX")


class UniverseItem(NamedTuple):
    ticker: str
    name: str
    sector: str


# Built from the instrument registry (D5): the stocks of each market, in registry order.
UNIVERSES: dict[Market, list[UniverseItem]] = {
    market: [
        UniverseItem(i.ticker, i.name, i.sector)
        for i in registry.all_instruments()
        if i.type == "stock" and i.market == market
    ]
    for market in MARKETS
}

INDEX_FOR: dict[Market, str] = {"US": "^GSPC", "SGX": "^STI", "IDX": "^JKSE"}

_BY_TICKER: dict[str, tuple[Market, UniverseItem]] = {
    item.ticker: (market, item) for market, items in UNIVERSES.items() for item in items
}


def parse_market(value: str) -> MarketParam:
    """Normalise a `market` query value; unknown markets are a 400."""
    norm = (value or "").strip().upper()
    if norm in ("GLOBAL", "US", "SGX", "IDX"):
        return norm  # type: ignore[return-value]
    raise HTTPException(status_code=400, detail="market must be one of GLOBAL, US, SGX, IDX")


def markets_for(market: MarketParam) -> tuple[Market, ...]:
    return MARKETS if market == "GLOBAL" else (market,)


def items_for(market: MarketParam) -> list[UniverseItem]:
    return [item for m in markets_for(market) for item in UNIVERSES[m]]


def tickers_for(market: MarketParam) -> list[str]:
    return [item.ticker for item in items_for(market)]


def market_of(ticker: str) -> Market | None:
    """Listing market of a ticker by suffix: .JK IDX, .SI SGX, no suffix US, anything else None."""
    t = ticker.strip().upper()
    if t.endswith(".JK"):
        return "IDX"
    if t.endswith(".SI"):
        return "SGX"
    if "." in t or "=" in t:
        return None
    return "US"


def lookup(ticker: str) -> UniverseItem | None:
    entry = _BY_TICKER.get(ticker.strip().upper())
    return entry[1] if entry else None
