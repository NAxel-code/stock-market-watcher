"""D4: one FX service — a USD snapshot with source and time; crosses derived from it; no typed-in fallback."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.services import data_collector, fx

T = "2026-12-08T09:00:00+00:00"


def _leg(ccy: str, rate: float, prev: float) -> dict:
    return {"currency": ccy, "symbol": f"USD{ccy}=X", "rate": rate, "previous_close": prev,
            "as_of": T, "status": "ok", "reason": None}


def _down(ccy: str) -> dict:
    return {"currency": ccy, "symbol": f"USD{ccy}=X", "rate": None, "previous_close": None,
            "as_of": None, "status": "not_connected", "reason": "Yahoo Finance returned no price"}


LEGS = {
    "SGD": _leg("SGD", 1.30, 1.31),
    "IDR": _leg("IDR", 16_000.0, 16_100.0),
    "JPY": _leg("JPY", 150.0, 150.0),
    "EUR": _leg("EUR", 0.90, 0.90),
}


@pytest.fixture(autouse=True)
def _fresh_cache():
    fx._snapshot_cache.clear()
    yield
    fx._snapshot_cache.clear()


def _with(legs: dict):
    return patch.object(fx, "_fetch_leg", side_effect=lambda ccy: legs[ccy])


def test_cross_rates_are_derived_from_the_usd_legs() -> None:
    with _with(LEGS):
        snap = fx.snapshot()
    pairs = {p["pair"]: p for p in snap["pairs"]}
    assert pairs["SGD/IDR"]["rate"] == pytest.approx(16_000 / 1.30)
    assert pairs["SGD/IDR"]["derived_from"] == ["USDSGD=X", "USDIDR=X"]
    assert pairs["EUR/USD"]["rate"] == pytest.approx(1 / 0.90)
    assert pairs["USD/IDR"]["change"] == pytest.approx(-100.0)
    assert snap["source"] == "Yahoo Finance" and snap["as_of"] == T


def test_a_missing_leg_is_not_connected_never_a_typed_in_number() -> None:
    legs = {**LEGS, "IDR": _down("IDR")}
    with _with(legs):
        pairs = {p["pair"]: p for p in fx.snapshot()["pairs"]}
        with pytest.raises(fx.FXUnavailable, match="IDR"):
            fx.rate("SGD", "IDR")
    assert pairs["USD/IDR"]["status"] == "not_connected" and pairs["USD/IDR"]["rate"] is None
    assert pairs["SGD/IDR"]["status"] == "not_connected"
    assert pairs["USD/SGD"]["status"] == "ok"


def test_convert_fx_has_no_one_to_one_fallback() -> None:
    with _with({**LEGS, "IDR": _down("IDR")}):
        with pytest.raises(fx.FXUnavailable):
            data_collector.convert_fx(100.0, "IDR", "USD")
    fx._snapshot_cache.clear()
    with _with(LEGS):
        res = data_collector.convert_fx(16_000.0, "IDR", "USD")
    assert res["converted_amount"] == pytest.approx(1.0)
    assert res["source"] == "Yahoo Finance"


def test_unknown_currency_is_rejected() -> None:
    with _with(LEGS), pytest.raises(ValueError):
        fx.rate("USD", "XYZ")


def test_fx_endpoints(client: TestClient) -> None:
    with _with({**LEGS, "JPY": _down("JPY")}):
        body = client.get("/api/v1/fx").json()
        legacy = client.get("/api/v1/market/fx").json()
        down = client.get("/api/v1/market/convert", params={"amount": 1, "from_currency": "USD", "to_currency": "JPY"})
        bad = client.get("/api/v1/market/convert", params={"amount": 1, "from_currency": "USD", "to_currency": "XYZ"})
    assert body["base"] == "USD" and {leg["currency"] for leg in body["legs"]} == set(LEGS)
    # The legacy list only carries connected pairs: no JPY pair, and no typed-in stand-in.
    assert {r["pair"] for r in legacy["rates"]} == {"USD/SGD", "USD/IDR", "SGD/IDR", "EUR/USD"}
    assert down.status_code == 503 and "JPY" in down.json()["detail"]
    assert bad.status_code == 400


def test_historical_rate_is_the_close_on_or_before_the_day() -> None:
    from datetime import date
    from unittest.mock import MagicMock, patch

    import pandas as pd

    from app.services import fx

    fx._history_cache.clear()
    days = pd.DatetimeIndex(["2023-11-17", "2023-11-20", "2023-11-21"], tz="UTC")
    sgd = MagicMock()
    sgd.history.return_value = pd.DataFrame({"Close": [1.36, 1.34, 1.33]}, index=days)
    with patch("app.services.fx.yf.Ticker", return_value=sgd):
        assert fx.historical_rate("USD", "SGD", date(2023, 11, 20)) == 1.34
        assert fx.historical_rate("SGD", "USD", date(2023, 11, 19)) == pytest.approx(1 / 1.36)  # weekend: Friday's close
        with pytest.raises(fx.FXUnavailable):
            fx.historical_rate("USD", "SGD", date(2020, 1, 1))
    fx._history_cache.clear()
