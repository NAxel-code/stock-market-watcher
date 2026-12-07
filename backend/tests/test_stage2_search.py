"""B8: search returns primary US, SGX and IDX listings only (no HK warrants, ADRs, foreign lines or futures)."""

from unittest.mock import MagicMock, patch

from app.services import yahoo_finance as yf_service


def _q(symbol: str, exchange: str, name: str, quote_type: str = "EQUITY") -> dict:
    return {"symbol": symbol, "exchange": exchange, "quoteType": quote_type, "longname": name}


def _search(quotes: list[dict], query: str) -> list[str]:
    yf_service._search_cache.clear()
    with patch("app.services.yahoo_finance.yf.Search", return_value=MagicMock(quotes=quotes)):
        return [r.ticker for r in yf_service.search_tickers(query)]


def test_drops_warrants_adrs_and_foreign_lines() -> None:
    dbs = [
        _q("D05.SI", "SES", "DBS Group Holdings Ltd"),
        _q("DBSDY", "PNK", "DBS Group Holdings Ltd"),
        _q("54231.HK", "HKG", "DS_HSI RP29019"),
    ]
    assert _search(dbs, "DBS") == ["D05.SI"]
    bbca = [
        _q("BBCA", "BTS", "JPMorgan BetaBuilders Canada ETF", "ETF"),
        _q("BBCA.JK", "JKT", "PT Bank Central Asia Tbk"),
        _q("IBKD.SI", "SES", "PT Bank Central Asia Tbk"),  # Singapore depository receipt of BBCA
        _q("BBCA39.SA", "SAO", "J.P. Morgan Exchange-Traded Fund Trust"),
    ]
    assert _search(bbca, "BBCA") == ["BBCA", "BBCA.JK"]


def test_drops_us_warrants_and_futures() -> None:
    grab = [
        _q("GRAB", "NMS", "Grab Holdings Limited"),
        _q("GRABW", "NMS", "Grab Holdings Limited"),
        _q("SAAPL=F", "CME", "Apple single stock future", "FUTURE"),
        _q("UGBD.SI", "SES", "Grab Holdings Limited"),
    ]
    assert _search(grab, "Grab") == ["GRAB"]
