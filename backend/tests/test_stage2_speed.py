"""B9: MAS answers within 1 s and is cached; an unknown ticker fails fast and stays known as unknown."""

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from app.core.exceptions import StockNotFoundError
from app.services import intelligence
from app.services import yahoo_finance as yf_service


def test_mas_uses_a_one_second_timeout_and_is_cached() -> None:
    intelligence._mas_cache.clear()
    client = MagicMock()
    client.__enter__.return_value.get.side_effect = TimeoutError("slow")
    with patch("app.services.intelligence.httpx.Client", return_value=client) as made:
        first = intelligence._fetch_mas_sora()
        second = intelligence._fetch_mas_sora()
    intelligence._mas_cache.clear()
    assert made.call_count == 1 and made.call_args.kwargs["timeout"] == 1.0
    assert first == second and first["sora_pct"] is None and first["reason"]


def test_unknown_ticker_fails_once_then_from_memory() -> None:
    yf_service._quote_cache.clear()
    yf_service._not_found_cache.clear()
    class _NoPrice:  # what yfinance does for an unknown symbol: fast_info exists, its fields raise
        @property
        def last_price(self):
            raise KeyError("currentTradingPeriod")

    t = MagicMock()
    t.fast_info = _NoPrice()
    t.info = {"trailingPegRatio": None}
    t.history.return_value = pd.DataFrame()
    with patch("yfinance.Ticker", return_value=t) as made:
        for _ in range(2):
            with pytest.raises(StockNotFoundError):
                yf_service.get_quote("ZZQX.SI")
        with pytest.raises(StockNotFoundError):
            yf_service.get_history("ZZQX.SI", "1m")
    yf_service._not_found_cache.clear()
    assert made.call_count == 1  # the second quote and the history request never reach Yahoo
    assert t.history.call_count == 1  # no 1-minute bar lookup once the price is known to be missing
