"""Instrument registry endpoints (D5)."""

from fastapi import APIRouter, HTTPException, Query, Response

from app.services import registry

router = APIRouter(prefix="/instruments", tags=["instruments"])

_CACHE = "public, max-age=3600"


@router.get("")
def list_instruments(
    response: Response,
    market: str | None = Query(default=None, description="US, SGX, IDX or LSE"),
    type: str | None = Query(default=None, description="stock, etf or index"),
) -> dict:
    items = [
        i
        for i in registry.all_instruments()
        if (not market or i.market == market.strip().upper()) and (not type or i.type == type.strip().lower())
    ]
    response.headers["Cache-Control"] = _CACHE
    return {"total": len(items), "instruments": [i.to_dict() for i in items]}


@router.get("/{ticker}")
def get_instrument(ticker: str, response: Response) -> dict:
    inst = registry.get(ticker)
    if inst is None:
        raise HTTPException(status_code=404, detail=f"{ticker.upper()} is not in the instrument registry")
    response.headers["Cache-Control"] = _CACHE
    return inst.to_dict()
