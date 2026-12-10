from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.core.security import require_admin
from app.models.schemas import (
    CalendarEventsResponse,
    FXRatesResponse,
    MacroResponse,
    MarketsOverviewResponse,
    MarketStatusResponse,
    MarketSummaryResponse,
    MoversResponse,
    NewsFeedResponse,
    ScreenerResponse,
    SectorsResponse,
)
from app.services import data_collector, intelligence, market_layers, markets_screen
from app.services import yahoo_finance as yf_service
from app.services.market_universe import parse_market

MARKET_QUERY = Query(default="GLOBAL", description="Market layer: GLOBAL, US, SGX, IDX")

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/overview", response_model=MarketsOverviewResponse)
def get_markets_overview_endpoint(response: Response) -> MarketsOverviewResponse:
    """Get multi-asset markets screen overview: Indices, ETFs, FX, Yields, Commodities, and Unusual Moves."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=60, stale-while-revalidate=120"
    return markets_screen.get_markets_overview()


@router.get("/summary", response_model=MarketSummaryResponse)
def get_market_summary(response: Response) -> MarketSummaryResponse:
    """Get market indices (US + IDX + SGX) and top movers."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=60, stale-while-revalidate=120"
    return yf_service.get_market_summary()


@router.get("/status", response_model=MarketStatusResponse)
def get_market_status(response: Response) -> MarketStatusResponse:
    """Get real-time market operational status and sessions for IDX (WIB), SGX (SGT), and US (EST)."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=60, stale-while-revalidate=120"
    return yf_service.get_all_market_statuses()


@router.get("/fx", response_model=FXRatesResponse)
def get_fx_rates(response: Response) -> FXRatesResponse:
    """Get live foreign exchange rates (USD/SGD, USD/IDR, USD/JPY, SGD/IDR, SGD/JPY, EUR/USD)."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=60, stale-while-revalidate=120"
    return yf_service.get_live_fx_rates()


@router.get("/convert")
def convert_currency(
    amount: float = Query(default=1.0, gt=0, description="Amount to convert"),
    from_currency: str = Query(default="USD", description="Source 3-letter currency code"),
    to_currency: str = Query(default="IDR", description="Target 3-letter currency code"),
):
    """Unified FX conversion endpoint using live rates and triangulation."""
    try:
        return data_collector.convert_fx(amount, from_currency, to_currency)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/health")
def get_data_health(response: Response):
    """Retrieve data health, collection metrics, latency, and stale tracking."""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return data_collector.get_health_telemetry()


@router.post("/collect", dependencies=[Depends(require_admin)])
def trigger_data_collection():
    """Manual trigger for market data collection and cache warming (admin only, SEC2)."""
    return data_collector.run_collection_cycle()


@router.get("/macro", response_model=MacroResponse)
def get_macro_intelligence(response: Response, market: str = MARKET_QUERY):
    """US Treasury curve, MAS SORA, World Bank CPI, central banks, FX (from the FX service) and commodities."""
    response.headers["Cache-Control"] = "public, max-age=300, s-maxage=300"
    return intelligence.get_live_macro_data(market=parse_market(market))


@router.get("/news", response_model=NewsFeedResponse)
def get_news_feed(
    response: Response,
    lens: str = Query(default="ALL", description="Topic lens: ALL, TECH, MACRO, MARKETS"),
    market: str = MARKET_QUERY,
):
    """Headlines from each market's RSS feeds, newest first; feeds that did not answer are listed by name."""
    response.headers["Cache-Control"] = "public, max-age=180, s-maxage=180"
    return intelligence.get_live_news_feed(lens=lens, market=parse_market(market))


@router.get("/calendar", response_model=CalendarEventsResponse)
def get_calendar_events(response: Response, market: str = MARKET_QUERY):
    """Quarter tracker and upcoming earnings, ex-dividend, macro and exchange-holiday dates, each with its source."""
    response.headers["Cache-Control"] = "public, max-age=600, s-maxage=600"
    return intelligence.get_live_calendar_events(market=parse_market(market))


@router.get("/models", dependencies=[Depends(require_admin)])
def get_models_overview(
    response: Response,
    base_currency: str = Query(default="USD", description="Base reporting currency (USD, SGD, IDR)"),
    market: str = MARKET_QUERY,
):
    """Live 10-Month SMA trend signals, portfolio concentration, and first-order stress tests (admin only)."""
    response.headers["Cache-Control"] = "private, max-age=300"
    return intelligence.get_live_models_overview(base_currency=base_currency, market=parse_market(market))



@router.get("/movers", response_model=MoversResponse)
def get_market_movers(response: Response, market: str = MARKET_QUERY) -> MoversResponse:
    """Top gainers, losers and most active names in a market layer (GLOBAL = all three markets)."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=60"
    return market_layers.get_movers(parse_market(market))


@router.get("/sectors", response_model=SectorsResponse)
def get_market_sectors(response: Response, market: str = MARKET_QUERY) -> SectorsResponse:
    """Average daily change per sector in a market layer."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=60"
    return market_layers.get_sectors(parse_market(market))


@router.get("/screener", response_model=ScreenerResponse)
def get_market_screener(
    response: Response,
    market: str = MARKET_QUERY,
    max_from_high: float | None = Query(default=None, le=0, ge=-100, description="e.g. -20 = 20%+ below 52w high"),
    min_change: float | None = Query(default=None, ge=-100, le=100),
    sector: str | None = Query(default=None, max_length=40),
) -> ScreenerResponse:
    """Live screen over a market universe."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=60"
    return market_layers.get_screener(parse_market(market), max_from_high=max_from_high, min_change=min_change, sector=sector)
