"""FX endpoint (D4): the USD snapshot with source and time, and every pair derived from it."""

from fastapi import APIRouter, Response

from app.services import fx

router = APIRouter(prefix="/fx", tags=["fx"])


@router.get("")
def get_fx(response: Response) -> dict:
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=60"
    return fx.snapshot()
