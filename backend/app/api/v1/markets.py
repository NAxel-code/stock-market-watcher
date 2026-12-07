"""Market profile endpoints: sessions in SGT, holidays, settlement and price limits."""

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Response

from app.services import market_profiles

router = APIRouter(prefix="/markets", tags=["markets"])

_CACHE = "public, max-age=300"


@router.get("")
def list_markets(response: Response, on: date | None = Query(default=None, alias="date")) -> dict:
    response.headers["Cache-Control"] = _CACHE
    return {"markets": market_profiles.all_profiles(on)}


@router.get("/{code}")
def get_market(code: str, response: Response, on: date | None = Query(default=None, alias="date")) -> dict:
    try:
        result = market_profiles.profile(code, on)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown market {code.upper()}; use US, SGX, IDX or LSE") from None
    response.headers["Cache-Control"] = _CACHE
    return result
