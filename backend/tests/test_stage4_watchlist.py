"""Stage 4 page 5 (Watchlist): the correlation matrix is computed from real history or refused with the reason."""

from datetime import date, timedelta
from unittest.mock import patch

import numpy as np
import pytest

from app.core.exceptions import StockNotFoundError
from app.models.schemas import HistoryPoint, StockHistoryResponse
from app.services.technical_desk import calculate_watchlist_correlation

START = date(2026, 1, 5)  # a Monday; a year of weekdays crosses both US DST changes


def _us_offset(d: date) -> str:
    return "-04:00" if date(2026, 3, 8) <= d < date(2026, 11, 1) else "-05:00"


def _history(ticker: str, closes: np.ndarray, offset=_us_offset) -> StockHistoryResponse:
    days = [START + timedelta(days=i) for i in range(400) if (START + timedelta(days=i)).weekday() < 5][: len(closes)]
    pts = [HistoryPoint(timestamp=f"{d.isoformat()}T00:00:00{offset(d)}", open=c, high=c, low=c, close=c, volume=0)
           for d, c in zip(days, closes, strict=True)]
    return StockHistoryResponse(ticker=ticker, period="1y", data=pts)


def _fake(series: dict[str, StockHistoryResponse]):
    def get_history(ticker: str, period: str = "1y") -> StockHistoryResponse:
        if ticker not in series:
            raise StockNotFoundError(ticker)
        return series[ticker]
    return get_history


def _run(series, tickers):
    with patch("app.services.yahoo_finance.get_history", side_effect=_fake(series)):
        return calculate_watchlist_correlation(tickers)


rng = np.random.default_rng(7)
common = rng.normal(0, 0.01, 250)
a = 100 * np.cumprod(1 + common + rng.normal(0, 0.004, 250))
b = 100 * np.cumprod(1 + common + rng.normal(0, 0.004, 250))


def test_us_history_across_dst_is_used() -> None:
    res = _run({"AAPL": _history("AAPL", a), "MSFT": _history("MSFT", b)}, ["AAPL", "MSFT"])
    assert res.tickers == ["AAPL", "MSFT"]
    assert res.raw_correlation[0][1] > 0.5


def test_too_little_history_is_refused_not_an_identity_matrix() -> None:
    with pytest.raises(ValueError, match="No usable price history for: MSFT, NVDA"):
        _run({"AAPL": _history("AAPL", a)}, ["AAPL", "MSFT", "NVDA"])


def test_a_dropped_ticker_is_named() -> None:
    series = {"AAPL": _history("AAPL", a), "MSFT": _history("MSFT", b)}
    res = _run(series, ["AAPL", "MSFT", "NOPE"])
    assert res.tickers == ["AAPL", "MSFT"]
    assert "No usable price history for: NOPE" in res.interpretation


def test_endpoint_returns_the_reason(client) -> None:
    with patch("app.services.yahoo_finance.get_history", side_effect=_fake({})):
        res = client.post("/api/v1/watchlist/correlation", json={"tickers": ["AAPL", "MSFT"]})
    assert res.status_code == 422
    assert "No usable price history" in res.json()["detail"]
