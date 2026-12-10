"""Per-stock results, news and filings (D1).

Each answer is {ticker, status, source, as_of, reason, items}; a block whose source is not connected says so
instead of borrowing another company's data.

- Results: Yahoo Finance quarterly income statement (fine for beta; licensing is D8).
- News: Yahoo Finance headlines for the ticker; when Yahoo has none, a Google News search on the registry name.
- Filings: US from SEC EDGAR (needs SEC_USER_AGENT, a contact SEC requires on every request). SGX and IDX
  filings stay not connected until a data vendor is chosen.
"""

import math
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

import httpx
import yfinance as yf
from cachetools import TTLCache

from app.core.config import settings
from app.core.tls import shared_tls_context
from app.services import registry
from app.services.intelligence import _parse_rss_feed

_results_cache: TTLCache = TTLCache(maxsize=256, ttl=6 * 3600)
_news_cache: TTLCache = TTLCache(maxsize=256, ttl=15 * 60)
_filings_cache: TTLCache = TTLCache(maxsize=256, ttl=3600)
_cik_cache: TTLCache = TTLCache(maxsize=1, ttl=24 * 3600)

FILING_FORMS = {"10-K", "10-Q", "8-K", "20-F", "6-K", "DEF 14A", "S-1"}


def clear_caches() -> None:
    for cache in (_results_cache, _news_cache, _filings_cache, _cik_cache):
        cache.clear()


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _answer(ticker: str, status: str, source: str, items: list, reason: str | None = None, **extra: Any) -> dict:
    return {"ticker": ticker, "status": status, "source": source, "as_of": _now(), "reason": reason,
            "items": items, **extra}


def _num(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _today() -> date:
    return datetime.now(ZoneInfo("Asia/Singapore")).date()


def _upcoming(value: Any) -> str | None:
    """First date in a Yahoo calendar field that is today or later (SGT), as ISO; past dates are not "next"."""
    for d in value if isinstance(value, list) else [value]:
        if isinstance(d, datetime):
            d = d.date()
        if isinstance(d, date) and d >= _today():
            return d.isoformat()
    return None


def results(ticker: str) -> dict:
    t = ticker.strip().upper()
    if t in _results_cache:
        return _results_cache[t]
    source = "Yahoo Finance"
    try:
        tk = yf.Ticker(t)
        stmt = tk.quarterly_income_stmt
        if stmt is None or stmt.empty:
            return _answer(t, "not_connected", source, [], f"{source} has no quarterly statement for {t}")

        def row(name: str, col: Any) -> float | None:
            return _num(stmt.at[name, col]) if name in stmt.index else None

        # yfinance 1.7 sends "Operating Revenue" and no "Total Revenue" row for these names (AAPL, D05.SI, BBCA.JK).
        revenue_row = "Total Revenue" if "Total Revenue" in stmt.index else "Operating Revenue"

        items = [
            {
                "period_end": col.date().isoformat(),
                "revenue": row(revenue_row, col),
                "net_income": row("Net Income", col),
                "eps_diluted": row("Diluted EPS", col),
            }
            for col in list(stmt.columns)[:4]
        ]
        try:
            currency = tk.get_info().get("financialCurrency")
        except Exception:
            currency = None
        try:
            cal = tk.calendar or {}
        except Exception:
            cal = {}
        if not isinstance(cal, dict):
            cal = {}
        # Yahoo does not say whether a date is confirmed: the page labels both as Yahoo estimates (as B3 does).
        answer = _answer(t, "ok", source, items, currency=currency,
                         next_earnings=_upcoming(cal.get("Earnings Date")),
                         next_ex_dividend=_upcoming(cal.get("Ex-Dividend Date")))
    except Exception as exc:
        return _answer(t, "not_connected", source, [], f"{source} request failed: {exc}")
    _results_cache[t] = answer
    return answer


def _rss(url: str, source: str) -> list[dict]:
    return _parse_rss_feed(url, source, "STOCK", "STOCK")


def news(ticker: str) -> dict:
    t = ticker.strip().upper()
    if t in _news_cache:
        return _news_cache[t]
    # A feed that does not answer (it raises on a bad status) is named in the reason, never a 500.
    failed: list[str] = []

    def fetch(url: str, feed: str) -> list[dict]:
        try:
            return _rss(url, feed)
        except Exception as exc:
            failed.append(f"{feed}: {exc}")
            return []

    items = fetch(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={quote_plus(t)}&region=US&lang=en-US", "Yahoo Finance")
    source = "Yahoo Finance"
    if not items:
        inst = registry.get(t)
        if inst is None:
            return _answer(t, "not_connected", source, [], f"No headlines for {t} and no registry name to search")
        name = inst.name.replace(" Tbk", "").replace("PT ", "")
        query = quote_plus(f'"{name}" when:30d')
        found = fetch(f"https://news.google.com/rss/search?q={query}&hl=en&gl=US&ceid=US:en", "Google News")
        # Google loosens the phrase; keep only headlines that name this company or its ticker code.
        code = t.split(".")[0]
        items = [i for i in found if name.lower() in i["title"].lower() or code in i["title"].upper().split()]
        source = "Google News (company name search)"
    if not items:
        reason = f"Feeds did not answer ({'; '.join(failed)})" if failed else f"No recent headlines found for {t}"
        return _answer(t, "not_connected", source, [], reason)
    answer = _answer(t, "ok", source, items)
    _news_cache[t] = answer
    return answer


def _sec_headers() -> dict[str, str]:
    return {"User-Agent": settings.sec_user_agent.strip(), "Accept-Encoding": "gzip, deflate"}


def _cik_for(ticker: str) -> str | None:
    inst = registry.get(ticker)
    if inst is not None and inst.cik:
        return inst.cik
    if "map" not in _cik_cache:
        resp = httpx.get("https://www.sec.gov/files/company_tickers.json", headers=_sec_headers(), timeout=6.0, verify=shared_tls_context())
        resp.raise_for_status()
        _cik_cache["map"] = {row["ticker"].upper(): f"{int(row['cik_str']):010d}" for row in resp.json().values()}
    return _cik_cache["map"].get(ticker)


def filings(ticker: str) -> dict:
    t = ticker.strip().upper()
    source = "SEC EDGAR"
    inst = registry.get(t)
    market = inst.market if inst else ("US" if "." not in t else None)
    if market != "US":
        return _answer(t, "not_connected", "none", [],
                       f"No filings source for {market or 'this'} listings yet: waiting on a data vendor decision")
    if not settings.sec_user_agent.strip():
        return _answer(t, "not_connected", source, [], "SEC_USER_AGENT is not set (SEC requires a contact per request)")
    if t in _filings_cache:
        return _filings_cache[t]
    try:
        cik = _cik_for(t)
        if cik is None:
            return _answer(t, "not_connected", source, [], f"{t} has no CIK in SEC's ticker list")
        resp = httpx.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=_sec_headers(), timeout=6.0, verify=shared_tls_context())
        if resp.status_code != 200:
            return _answer(t, "not_connected", source, [], f"EDGAR answered HTTP {resp.status_code}")
        recent = resp.json()["filings"]["recent"]
        items = []
        for i, form in enumerate(recent["form"]):
            if form not in FILING_FORMS:
                continue
            accession = recent["accessionNumber"][i]
            items.append({
                "form": form,
                "filed": recent["filingDate"][i],
                "period": recent.get("reportDate", [""] * len(recent["form"]))[i] or None,
                "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/"
                f"{recent['primaryDocument'][i]}",
            })
            if len(items) == 10:
                break
    except Exception as exc:
        return _answer(t, "not_connected", source, [], f"EDGAR request failed: {exc}")
    answer = _answer(t, "ok", source, items)
    _filings_cache[t] = answer
    return answer
