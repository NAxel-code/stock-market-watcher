"""Per-market stock universes (US · SGX · IDX) shared by movers, map, sectors, screener and calendar.

GLOBAL is always the union of the three markets.
"""

from typing import Literal, NamedTuple

from fastapi import HTTPException

Market = Literal["US", "SGX", "IDX"]
MarketParam = Literal["GLOBAL", "US", "SGX", "IDX"]

MARKETS: tuple[Market, ...] = ("US", "SGX", "IDX")


class UniverseItem(NamedTuple):
    ticker: str
    name: str
    sector: str


UNIVERSES: dict[Market, list[UniverseItem]] = {
    "US": [
        UniverseItem("AAPL", "Apple", "Technology"),
        UniverseItem("NVDA", "NVIDIA", "Technology"),
        UniverseItem("MSFT", "Microsoft", "Technology"),
        UniverseItem("AMD", "Advanced Micro Devices", "Technology"),
        UniverseItem("GOOGL", "Alphabet", "Communication"),
        UniverseItem("META", "Meta Platforms", "Communication"),
        UniverseItem("NFLX", "Netflix", "Communication"),
        UniverseItem("DIS", "Walt Disney", "Communication"),
        UniverseItem("AMZN", "Amazon", "Consumer Cyclical"),
        UniverseItem("TSLA", "Tesla", "Consumer Cyclical"),
        UniverseItem("WMT", "Walmart", "Consumer Defensive"),
        UniverseItem("JPM", "JPMorgan Chase", "Financials"),
        UniverseItem("V", "Visa", "Financials"),
        UniverseItem("XOM", "Exxon Mobil", "Energy"),
        UniverseItem("JNJ", "Johnson & Johnson", "Healthcare"),
        UniverseItem("LLY", "Eli Lilly", "Healthcare"),
    ],
    "SGX": [
        UniverseItem("D05.SI", "DBS Group", "Financials"),
        UniverseItem("O39.SI", "OCBC Bank", "Financials"),
        UniverseItem("U11.SI", "UOB", "Financials"),
        UniverseItem("S68.SI", "Singapore Exchange", "Financials"),
        UniverseItem("Z74.SI", "Singtel", "Communication"),
        UniverseItem("C6L.SI", "Singapore Airlines", "Industrials"),
        UniverseItem("BN4.SI", "Keppel", "Industrials"),
        UniverseItem("S63.SI", "ST Engineering", "Industrials"),
        UniverseItem("C38U.SI", "CapitaLand Integrated Commercial Trust", "Real Estate"),
        UniverseItem("A17U.SI", "CapitaLand Ascendas REIT", "Real Estate"),
        UniverseItem("9CI.SI", "CapitaLand Investment", "Real Estate"),
        UniverseItem("F34.SI", "Wilmar International", "Consumer Defensive"),
        UniverseItem("Y92.SI", "Thai Beverage", "Consumer Defensive"),
        UniverseItem("G13.SI", "Genting Singapore", "Consumer Cyclical"),
    ],
    "IDX": [
        UniverseItem("BBCA.JK", "Bank Central Asia", "Financials"),
        UniverseItem("BBRI.JK", "Bank Rakyat Indonesia", "Financials"),
        UniverseItem("BMRI.JK", "Bank Mandiri", "Financials"),
        UniverseItem("BBNI.JK", "Bank Negara Indonesia", "Financials"),
        UniverseItem("TLKM.JK", "Telkom Indonesia", "Communication"),
        UniverseItem("ASII.JK", "Astra International", "Industrials"),
        UniverseItem("GOTO.JK", "GoTo Gojek Tokopedia", "Technology"),
        UniverseItem("ADRO.JK", "Alamtri Resources Indonesia", "Energy"),
        UniverseItem("PTBA.JK", "Bukit Asam", "Energy"),
        UniverseItem("BUMI.JK", "Bumi Resources", "Energy"),
        UniverseItem("PGAS.JK", "Perusahaan Gas Negara", "Utilities"),
        UniverseItem("ANTM.JK", "Aneka Tambang", "Basic Materials"),
        UniverseItem("ICBP.JK", "Indofood CBP", "Consumer Defensive"),
        UniverseItem("INDF.JK", "Indofood Sukses Makmur", "Consumer Defensive"),
        UniverseItem("AMRT.JK", "Sumber Alfaria Trijaya", "Consumer Defensive"),
        UniverseItem("UNVR.JK", "Unilever Indonesia", "Consumer Defensive"),
    ],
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
