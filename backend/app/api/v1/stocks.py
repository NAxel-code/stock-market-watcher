from fastapi import APIRouter, Depends, Query, Response

from app.core.security import require_admin
from app.models.schemas import (
    AnalysisDeskResponse,
    BacktestResponse,
    StockFilingsResponse,
    StockHistoryResponse,
    StockNewsResponse,
    StockQuoteResponse,
    StockResultsResponse,
    StockSearchResult,
)
from app.services import company_data
from app.services import yahoo_finance as yf_service

router = APIRouter(prefix="/stocks", tags=["stocks"])


@router.get("/search", response_model=list[StockSearchResult])
def search_stocks(
    response: Response,
    q: str = Query(..., min_length=1, max_length=50)
) -> list[StockSearchResult]:
    """Search stock tickers by keyword with primary listings ranked first."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=60, stale-while-revalidate=120"
    return yf_service.search_tickers(q)


@router.get("/batch", response_model=list[StockQuoteResponse])
def batch_quotes(
    response: Response,
    tickers: str = Query(..., description="Comma-separated ticker symbols, max 60")
) -> list[StockQuoteResponse]:
    """Get batch quotes for multiple tickers."""
    response.headers["Cache-Control"] = "public, max-age=30, s-maxage=30, stale-while-revalidate=60"
    ticker_list = [t.strip().upper() for t in tickers.split(",") if t.strip()][:60]
    return yf_service.get_batch_quotes(ticker_list)


@router.get("/{ticker}/quote", response_model=StockQuoteResponse)
def get_quote(ticker: str, response: Response) -> StockQuoteResponse:
    """Get real-time quote for a single ticker."""
    response.headers["Cache-Control"] = "public, max-age=30, s-maxage=30, stale-while-revalidate=60"
    return yf_service.get_quote(ticker.upper())


@router.get("/{ticker}/history", response_model=StockHistoryResponse)
def get_history(
    ticker: str,
    response: Response,
    period: str = Query(default="1m", pattern="^(1d|1w|1m|3m|1y)$"),
) -> StockHistoryResponse:
    """Get historical OHLCV data. Period: 1d, 1w, 1m, 3m, 1y."""
    response.headers["Cache-Control"] = "public, max-age=86400, s-maxage=86400, stale-while-revalidate=3600"
    return yf_service.get_history(ticker.upper(), period)


@router.get("/{ticker}/desk", response_model=AnalysisDeskResponse, dependencies=[Depends(require_admin)])
def get_technical_desk(
    ticker: str,
    response: Response,
) -> AnalysisDeskResponse:
    """Get institutional technical desk analysis report for ticker (admin only)."""
    response.headers["Cache-Control"] = "private, max-age=300"
    return yf_service.get_technical_desk(ticker.upper())


@router.get("/{ticker}/backtest", response_model=BacktestResponse, dependencies=[Depends(require_admin)])
def get_technical_desk_backtest(
    ticker: str,
    response: Response,
    period: str = Query(default="2y", pattern="^(1y|2y|5y)$"),
    initial_capital: float = Query(default=100_000.0, gt=0),
) -> BacktestResponse:
    """Run zero-lookahead walk-forward backtest of Technical Desk signals vs local benchmark."""
    response.headers["Cache-Control"] = "private, max-age=600"
    return yf_service.get_technical_desk_backtest(
        ticker.upper(),
        period=period,
        initial_capital=initial_capital,
    )


@router.get("/{ticker}/results", response_model=StockResultsResponse)
def get_results(ticker: str, response: Response) -> dict:
    """Last four quarters (revenue, net income, diluted EPS) and the next earnings and ex-dividend dates (D1)."""
    response.headers["Cache-Control"] = "public, max-age=3600"
    return company_data.results(ticker)


@router.get("/{ticker}/news", response_model=StockNewsResponse)
def get_stock_news(ticker: str, response: Response) -> dict:
    """Headlines for this ticker only, with source (D1)."""
    response.headers["Cache-Control"] = "public, max-age=300"
    return company_data.news(ticker)


@router.get("/{ticker}/filings", response_model=StockFilingsResponse)
def get_filings(ticker: str, response: Response) -> dict:
    """Regulatory filings: SEC EDGAR for US listings; SGX/IDX not connected yet (D1)."""
    response.headers["Cache-Control"] = "public, max-age=3600"
    return company_data.filings(ticker)
