"""D1: per-stock results, news and filings, each with status, source and time — never another company's data."""

from datetime import date
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.services import company_data


@pytest.fixture(autouse=True)
def _clear():
    company_data.clear_caches()
    yield
    company_data.clear_caches()


def _statement() -> pd.DataFrame:
    cols = [pd.Timestamp("2026-09-30"), pd.Timestamp("2026-06-30")]
    return pd.DataFrame(
        {cols[0]: [5.84e9, 3.0e9, float("nan")], cols[1]: [6.09e9, 3.1e9, float("nan")]},
        index=["Total Revenue", "Net Income", "Diluted EPS"],
    )


def test_results_come_from_the_tickers_own_statement() -> None:
    tk = MagicMock()
    tk.quarterly_income_stmt = _statement()
    tk.get_info.return_value = {"financialCurrency": "SGD"}
    tk.calendar = {"Earnings Date": [pd.Timestamp("2027-02-10").date()], "Ex-Dividend Date": date(2026, 12, 20)}
    with patch("app.services.company_data.yf.Ticker", return_value=tk) as made, \
            patch("app.services.company_data._today", return_value=date(2026, 12, 8)):
        res = company_data.results("d05.si")
    made.assert_called_with("D05.SI")
    assert res["status"] == "ok" and res["source"] == "Yahoo Finance" and res["currency"] == "SGD"
    assert res["items"][0] == {"period_end": "2026-09-30", "revenue": 5.84e9, "net_income": 3.0e9, "eps_diluted": None}
    assert res["next_earnings"] == "2027-02-10" and res["next_ex_dividend"] == "2026-12-20"


def test_revenue_from_operating_revenue_when_total_revenue_is_absent() -> None:
    col = pd.Timestamp("2026-09-30")
    tk = MagicMock()
    tk.quarterly_income_stmt = pd.DataFrame({col: [3.02e13, 1.57e13]}, index=["Operating Revenue", "Net Income"])
    tk.get_info.return_value = {"financialCurrency": "IDR"}
    tk.calendar = {}
    with patch("app.services.company_data.yf.Ticker", return_value=tk):
        res = company_data.results("BBCA.JK")
    assert res["items"] == [{"period_end": "2026-09-30", "revenue": 3.02e13, "net_income": 1.57e13, "eps_diluted": None}]


def test_past_calendar_dates_are_not_next() -> None:
    tk = MagicMock()
    tk.quarterly_income_stmt = _statement()
    tk.get_info.return_value = {}
    tk.calendar = {"Earnings Date": [date(2026, 10, 30)], "Ex-Dividend Date": date(2026, 11, 7)}
    with patch("app.services.company_data.yf.Ticker", return_value=tk), \
            patch("app.services.company_data._today", return_value=date(2026, 12, 8)):
        res = company_data.results("AAPL")
    assert res["next_earnings"] is None and res["next_ex_dividend"] is None
    assert res["currency"] is None  # no reporting currency from the source: the page shows plain numbers


def test_results_not_connected_when_the_source_has_nothing() -> None:
    tk = MagicMock()
    tk.quarterly_income_stmt = pd.DataFrame()
    with patch("app.services.company_data.yf.Ticker", return_value=tk):
        res = company_data.results("ZZZZ")
    assert res["status"] == "not_connected" and res["items"] == [] and res["reason"]


def test_news_falls_back_to_a_company_name_search() -> None:
    google = [{"title": "Bank Central Asia posts record profit", "url": "https://x/1", "source": "Google News"}]
    with patch("app.services.company_data._rss", side_effect=[[], google]) as rss:
        res = company_data.news("BBCA.JK")
    assert res["status"] == "ok" and res["items"] == google
    assert "Bank+Central+Asia" in rss.call_args_list[1].args[0]
    assert res["source"] == "Google News (company name search)"


def test_news_a_feed_that_fails_falls_back_instead_of_a_500() -> None:
    google = [{"title": "ES3 sees inflows as the STI rallies", "url": "https://x/2", "source": "Google News"}]
    with patch("app.services.company_data._rss", side_effect=[RuntimeError("HTTP 429"), google]):
        res = company_data.news("ES3.SI")
    assert res["status"] == "ok" and res["items"] == google


def test_news_says_which_feeds_failed_when_none_answer() -> None:
    with patch("app.services.company_data._rss", side_effect=[RuntimeError("HTTP 429"), RuntimeError("HTTP 503")]):
        res = company_data.news("ES3.SI")
    assert res["status"] == "not_connected" and res["items"] == []
    assert "Yahoo Finance: HTTP 429" in res["reason"] and "Google News: HTTP 503" in res["reason"]


def test_news_endpoint_does_not_500_when_the_feeds_fail(client) -> None:
    with patch("app.services.company_data._rss", side_effect=RuntimeError("HTTP 500")):
        res = client.get("/api/v1/stocks/ES3.SI/news")
    assert res.status_code == 200 and res.json()["status"] == "not_connected"


def test_filings_need_the_sec_contact(monkeypatch) -> None:
    monkeypatch.setattr(settings, "sec_user_agent", "")
    res = company_data.filings("AAPL")
    assert res["status"] == "not_connected" and "SEC_USER_AGENT" in res["reason"]


def test_filings_for_sgx_and_idx_wait_for_a_vendor(monkeypatch) -> None:
    monkeypatch.setattr(settings, "sec_user_agent", "Example Research ops@example.com")
    for t in ("D05.SI", "BBCA.JK"):
        res = company_data.filings(t)
        assert res["status"] == "not_connected" and "vendor" in res["reason"]


def test_us_filings_from_edgar(monkeypatch) -> None:
    monkeypatch.setattr(settings, "sec_user_agent", "Example Research ops@example.com")
    payload = {
        "filings": {
            "recent": {
                "form": ["4", "10-Q", "8-K"],
                "filingDate": ["2026-11-01", "2026-10-31", "2026-10-30"],
                "accessionNumber": ["0000320193-26-000001", "0000320193-26-000002", "0000320193-26-000003"],
                "primaryDocument": ["a.xml", "aapl-20260927.htm", "b.htm"],
                "reportDate": ["", "2026-09-27", ""],
            }
        }
    }
    resp = MagicMock(status_code=200)
    resp.json.return_value = payload
    with patch("app.services.company_data.httpx.get", return_value=resp) as get:
        res = company_data.filings("AAPL")
    assert get.call_args.kwargs["headers"]["User-Agent"] == "Example Research ops@example.com"
    assert "CIK0000320193.json" in get.call_args.args[0]
    assert [f["form"] for f in res["items"]] == ["10-Q", "8-K"]  # insider Form 4 left out
    assert res["items"][0]["url"].endswith("/320193/000032019326000002/aapl-20260927.htm")


def test_endpoints(client: TestClient) -> None:
    base = {"source": "Yahoo Finance", "as_of": "2026-12-08T00:00:00+00:00", "reason": None}
    quarter = {"period_end": "2026-09-30", "revenue": 5.84e9, "net_income": None, "eps_diluted": None}
    with patch.object(company_data, "results", return_value={**base, "ticker": "AAPL", "status": "ok",
                                                             "items": [quarter], "next_earnings": "2027-01-29"}):
        body = client.get("/api/v1/stocks/AAPL/results").json()
    assert body["items"] == [quarter] and body["next_earnings"] == "2027-01-29" and body["next_ex_dividend"] is None
    headline = {"title": "Apple beats", "link": "https://x/1", "source": "Yahoo Finance", "published_at": None,
                "published_display": "", "tags": ["STOCK"], "market": "STOCK"}
    with patch.object(company_data, "news", return_value={**base, "ticker": "AAPL", "status": "ok",
                                                          "items": [headline]}):
        body = client.get("/api/v1/stocks/AAPL/news").json()
    assert body["items"][0]["title"] == "Apple beats" and "tags" not in body["items"][0]
    with patch.object(company_data, "filings", return_value={**base, "ticker": "D05.SI", "status": "not_connected",
                                                             "source": "none", "reason": "waiting on a vendor",
                                                             "items": []}):
        body = client.get("/api/v1/stocks/D05.SI/filings").json()
    assert body["status"] == "not_connected" and body["reason"] == "waiting on a vendor"


def test_name_search_drops_headlines_about_something_else() -> None:
    google = [
        {"title": "Bank Central Asia Tbk Will Distribute Q4 Interim Dividend", "link": "https://x/1"},
        {"title": "BBCA shares climb after results", "link": "https://x/2"},
        {"title": "Uzbekistan proposes Central Asia climate plan", "link": "https://x/3"},
    ]
    with patch("app.services.company_data._rss", side_effect=[[], google]):
        res = company_data.news("BBCA.JK")
    assert [i["link"] for i in res["items"]] == ["https://x/1", "https://x/2"]
