"""Portfolio Tracker API Router with persistent cloud holdings storage."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.core.security import get_owner_id
from app.db.store import store
from app.models.schemas import (
    PortfolioAnalysisResponse,
    PortfolioAnalyzeRequest,
    PortfolioCashflowItem,
    PortfolioDividendItem,
    PortfolioHoldingItem,
    PortfolioHoldingsReplaceRequest,
)
from app.services import portfolio_engine

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("/default", response_model=list[PortfolioHoldingItem])
def get_default_institutional_holdings(response: Response) -> list[PortfolioHoldingItem]:
    """Get the default institutional multi-asset model portfolio holdings."""
    response.headers["Cache-Control"] = "public, max-age=300"
    return portfolio_engine.DEFAULT_INSTITUTIONAL_PORTFOLIO


@router.get("/holdings", response_model=list[PortfolioHoldingItem])
def get_saved_portfolio_holdings(
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> list[PortfolioHoldingItem]:
    """Fetch user/workspace cloud-persisted portfolio holdings, seeding institutional model if empty."""
    rows = store.list_portfolio_holdings(owner_id)
    if not rows:
        seeded = [h.model_dump() for h in portfolio_engine.DEFAULT_INSTITUTIONAL_PORTFOLIO]
        rows = store.replace_portfolio_holdings(owner_id, seeded)
    return [PortfolioHoldingItem(**r) for r in rows]


@router.post("/holdings", response_model=PortfolioHoldingItem)
def upsert_portfolio_holding(
    holding: PortfolioHoldingItem,
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> PortfolioHoldingItem:
    """Create or update a portfolio holding in persistent storage."""
    saved = store.upsert_portfolio_holding(owner_id, holding.model_dump())
    return PortfolioHoldingItem(**saved)


@router.put("/holdings", response_model=list[PortfolioHoldingItem])
def replace_portfolio_holdings(
    payload: PortfolioHoldingsReplaceRequest,
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> list[PortfolioHoldingItem]:
    """Replace the caller's full persisted portfolio holdings list."""
    rows = store.replace_portfolio_holdings(owner_id, [h.model_dump() for h in payload.holdings])
    return [PortfolioHoldingItem(**r) for r in rows]


@router.delete("/holdings/{holding_id}", response_model=dict)
def delete_portfolio_holding(
    holding_id: str,
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> dict:
    """Delete a persisted portfolio holding owned by caller."""
    deleted = store.delete_portfolio_holding(owner_id, holding_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Holding not found")
    return {"status": "success", "deleted_id": holding_id}


@router.post("/holdings/reset", response_model=list[PortfolioHoldingItem])
def reset_portfolio_holdings(
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> list[PortfolioHoldingItem]:
    """Reset persisted portfolio holdings to the default institutional model."""
    seeded = [h.model_dump() for h in portfolio_engine.DEFAULT_INSTITUTIONAL_PORTFOLIO]
    rows = store.replace_portfolio_holdings(owner_id, seeded)
    return [PortfolioHoldingItem(**r) for r in rows]


@router.get("/analyze", response_model=PortfolioAnalysisResponse)
def get_portfolio_analysis(
    response: Response,
    base_currency: str = Query(default="SGD", description="Base reporting currency (SGD, USD, IDR)"),
) -> PortfolioAnalysisResponse:
    """Analyze the default institutional portfolio in the specified base currency."""
    response.headers["Cache-Control"] = "public, max-age=60"
    return portfolio_engine.analyze_portfolio(
        holdings=portfolio_engine.DEFAULT_INSTITUTIONAL_PORTFOLIO,
        base_currency=base_currency,
    )


@router.post("/analyze", response_model=PortfolioAnalysisResponse)
def post_analyze_custom_portfolio(
    request: PortfolioAnalyzeRequest,
    response: Response,
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> PortfolioAnalysisResponse:
    """Analyze custom user-supplied portfolio holdings with institutional attribution and risk rules."""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    cashflows = [PortfolioCashflowItem(**r) for r in store.list_cashflows(owner_id)]
    dividends = [PortfolioDividendItem(**r) for r in store.list_dividends(owner_id)]
    return portfolio_engine.analyze_portfolio(
        holdings=request.holdings,
        base_currency=request.base_currency,
        cashflows=cashflows,
        dividends=dividends,
        id_dividend_tax_rate=request.id_dividend_tax_rate,
    )


@router.get("/cashflows", response_model=list[PortfolioCashflowItem])
def get_portfolio_cashflows(
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> list[PortfolioCashflowItem]:
    """List recorded deposits and withdrawals for TWRR/Modified Dietz track record."""
    return [PortfolioCashflowItem(**r) for r in store.list_cashflows(owner_id)]


@router.post("/cashflows", response_model=PortfolioCashflowItem)
def add_portfolio_cashflow(
    flow: PortfolioCashflowItem,
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> PortfolioCashflowItem:
    """Record a deposit or withdrawal cashflow."""
    saved = store.add_cashflow(owner_id, flow.model_dump())
    return PortfolioCashflowItem(**saved)


@router.delete("/cashflows/{flow_id}", response_model=dict)
def delete_portfolio_cashflow(
    flow_id: str,
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> dict:
    """Delete a recorded cashflow."""
    if not store.delete_cashflow(owner_id, flow_id):
        raise HTTPException(status_code=404, detail="Cashflow not found")
    return {"status": "success", "deleted_id": flow_id}


@router.get("/dividends", response_model=list[PortfolioDividendItem])
def get_portfolio_dividends(
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> list[PortfolioDividendItem]:
    """List actual paid dividend records (gross, tax withheld, net)."""
    return [PortfolioDividendItem(**r) for r in store.list_dividends(owner_id)]


@router.post("/dividends", response_model=PortfolioDividendItem)
def add_portfolio_dividend(
    div: PortfolioDividendItem,
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> PortfolioDividendItem:
    """Record an actual dividend payout with automatic US (30%) or IDX (20%) withholding if tax_rate_pct is omitted."""
    payload = div.model_dump()
    if payload.get("tax_rate_pct") is None:
        t_upper = div.ticker.upper()
        if t_upper.endswith(".JK"):
            rate = 20.0
        elif t_upper.endswith(".SI") or t_upper.endswith(".L"):
            rate = 0.0
        else:
            rate = 30.0
        payload["tax_rate_pct"] = rate
        payload["tax_withheld"] = round(div.gross_amount * (rate / 100.0), 4)
        payload["net_amount"] = round(div.gross_amount - payload["tax_withheld"], 4)
    saved = store.add_dividend(owner_id, payload)
    return PortfolioDividendItem(**saved)


@router.delete("/dividends/{div_id}", response_model=dict)
def delete_portfolio_dividend(
    div_id: str,
    owner_id: Annotated[str, Depends(get_owner_id)],
) -> dict:
    """Delete a recorded dividend payout."""
    if not store.delete_dividend(owner_id, div_id):
        raise HTTPException(status_code=404, detail="Dividend record not found")
    return {"status": "success", "deleted_id": div_id}
