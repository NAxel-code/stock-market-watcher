from datetime import UTC, datetime

from app.models.schemas import SecurityMasterItem, SecurityMasterResponse
from app.services import registry
from app.services import yahoo_finance as yf_service

_ASSET_TYPE = {"stock": "EQUITY", "etf": "ETF", "index": "INDEX"}

# Seeded from the instrument registry (D5); the registry is the source of truth.
DEFAULT_SECURITIES: dict[str, SecurityMasterItem] = {
    i.ticker: SecurityMasterItem(
        ticker=i.ticker,
        name=i.name,
        exchange=i.market,
        currency=i.currency,
        asset_type=_ASSET_TYPE[i.type],
        sector=i.sector,
        isin=i.isin,
        cik=i.cik,
        is_primary=True,
    )
    for i in registry.all_instruments()
}

# Runtime memory security master repository
_security_cache: dict[str, SecurityMasterItem] = dict(DEFAULT_SECURITIES)


def get_security(ticker: str) -> SecurityMasterItem | None:
    """Retrieve security metadata by ticker, with dynamic fallback resolution."""
    symbol = ticker.strip().upper()
    if symbol in _security_cache:
        return _security_cache[symbol]

    # Dynamic lookup via quote service
    try:
        quote = yf_service.get_quote(symbol)
        exchange = "IDX" if symbol.endswith(".JK") else "SGX" if symbol.endswith(".SI") else "US"
        sec = SecurityMasterItem(
            ticker=quote.ticker,
            name=quote.company_name,
            exchange=exchange,
            currency=quote.currency,
            asset_type="EQUITY",
            sector=quote.sector,
            industry=quote.industry,
            is_primary=True,
        )
        _security_cache[symbol] = sec
        return sec
    except Exception:
        return None


def list_securities(
    exchange: str | None = None,
    sector: str | None = None,
    asset_type: str | None = None,
    query: str | None = None,
    limit: int = 50,
) -> SecurityMasterResponse:
    """Search and filter the security master universe."""
    items = list(_security_cache.values())

    if exchange:
        exch = exchange.strip().upper()
        items = [s for s in items if s.exchange.upper() == exch]

    if sector:
        sec = sector.strip().lower()
        items = [s for s in items if s.sector and s.sector.strip().lower() == sec]

    if asset_type:
        atype = asset_type.strip().upper()
        items = [s for s in items if s.asset_type.upper() == atype]

    if query:
        q = query.strip().upper()
        items = [s for s in items if q in s.ticker.upper() or q in s.name.upper()]

    limited = items[:limit]
    return SecurityMasterResponse(
        total=len(items),
        securities=limited,
        as_of=datetime.now(UTC).isoformat(),
    )


def upsert_security(item: SecurityMasterItem) -> SecurityMasterItem:
    """Upsert a security into the master repository."""
    _security_cache[item.ticker.upper()] = item
    return item
