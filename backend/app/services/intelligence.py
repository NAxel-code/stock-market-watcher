"""Live Market Intelligence Service for Macro, News, Calendar, and Models pages.

Uses free, zero-API-key live sources:
- US Treasury Daily Par Yield Curve CSV (home.treasury.gov) with yfinance (^IRX/^FVX/^TNX/^TYX) fallback
- Monetary Authority of Singapore (MAS) SORA overnight API (eservices.mas.gov.sg)
- Bank Indonesia BI-Rate table (bi.go.id), with a hand-entered rate when the page cannot be read
- World Bank CPI YoY API (api.worldbank.org)
- Yahoo Finance, CNBC, and Google News RSS feeds for live financial headlines
- yfinance corporate calendar (.calendar) for upcoming earnings and ex-dividend dates
- yfinance 1-year monthly closes for 10-Month SMA trend signals and live portfolio stress tests
"""

import csv
import io
import logging
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import yfinance as yf
from cachetools import TTLCache

from app.core.tls import shared_tls_context
from app.services import fx, macro_calendar
from app.services.fx import FXUnavailable
from app.services.market_universe import MarketParam, markets_for, tickers_for

logger = logging.getLogger(__name__)

_macro_cache: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=8, ttl=600)
# B9: SORA is published once a day; its answer (or MAS being down) is kept for 30 minutes.
_mas_cache: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=1, ttl=1800)
_news_cache: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=32, ttl=300)
_calendar_cache: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=8, ttl=1800)
_models_cache: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=16, ttl=600)

_HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; TetraHedge/1.0)"}


def _fetch_us_treasury_curve() -> dict[str, Any]:
    """Fetch official US Treasury par yield curve (latest vs ~1 month ago)."""
    year = datetime.now(UTC).year
    url = (
        f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
        f"daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&page&_format=csv"
    )
    tenors = ["1 Mo", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "5 Yr", "10 Yr", "30 Yr"]
    tenor_labels = ["1M", "3M", "6M", "1Y", "2Y", "5Y", "10Y", "30Y"]

    try:
        with httpx.Client(verify=shared_tls_context(), timeout=8.0, follow_redirects=True, headers=_HTTP_HEADERS) as client:
            resp = client.get(url)
            if resp.status_code == 200 and "10 Yr" in resp.text:
                rows = list(csv.DictReader(io.StringIO(resp.text)))
                if rows:
                    # Treasury CSV is sorted newest-first or oldest-first depending on endpoint; normalize by date
                    rows_sorted = sorted(
                        rows,
                        key=lambda r: datetime.strptime(r["Date"], "%m/%d/%Y"),
                        reverse=True,
                    )
                    latest = rows_sorted[0]
                    month_ago = rows_sorted[min(21, len(rows_sorted) - 1)]
                    curve = []
                    for col, lbl in zip(tenors, tenor_labels):
                        val_now = float(latest[col]) if latest.get(col) else None
                        val_1m = float(month_ago[col]) if month_ago.get(col) else None
                        chg_bps = round((val_now - val_1m) * 100, 1) if (val_now is not None and val_1m is not None) else None
                        curve.append({
                            "tenor": lbl,
                            "yield_pct": val_now,
                            "yield_1m_ago_pct": val_1m,
                            "change_1m_bps": chg_bps,
                        })
                    y10 = next((c["yield_pct"] for c in curve if c["tenor"] == "10Y"), None)
                    y2 = next((c["yield_pct"] for c in curve if c["tenor"] == "2Y"), None)
                    spread = round(y10 - y2, 2) if (y10 is not None and y2 is not None) else None
                    return {
                        "source": "US Treasury Daily Par Yield Curve",
                        "as_of_date": latest["Date"],
                        "curve": curve,
                        "spread_10y_2y": spread,
                    }
    except Exception as exc:
        logger.debug("US Treasury CSV fetch failed, falling back to yfinance: %s", exc)

    # Fallback via yfinance Treasury yield indices
    yf_map = [("3M", "^IRX"), ("5Y", "^FVX"), ("10Y", "^TNX"), ("30Y", "^TYX")]
    curve = []
    last_day: str | None = None
    for lbl, sym in yf_map:
        try:
            h = yf.Ticker(sym).history(period="2mo", interval="1d")
            if not h.empty:
                last_day = max(last_day, h.index[-1].date().isoformat()) if last_day else h.index[-1].date().isoformat()
                now_v = round(float(h["Close"].iloc[-1]), 2)
                # "vs 1 month ago" means 21 trading days back, not the first bar of a 2-month window.
                prev_v = round(float(h["Close"].iloc[-22]), 2) if len(h) >= 22 else None
                curve.append({
                    "tenor": lbl,
                    "yield_pct": now_v,
                    "yield_1m_ago_pct": prev_v,
                    "change_1m_bps": round((now_v - prev_v) * 100, 1) if prev_v is not None else None,
                })
        except Exception:
            continue

    return {
        "source": "Yahoo Finance Treasury Indices (Fallback)",
        "as_of_date": last_day,  # the date of the data, not the date it was fetched
        "curve": curve,
        "spread_10y_2y": None,
    }


def _fetch_mas_sora() -> dict[str, Any]:
    """Live SORA from the MAS open API (D3). No typed-in rate: when MAS does not answer, the reason is returned.

    B9: a 1 s timeout and a 30-minute cache, so a slow MAS no longer holds up the Global and SGX macro pages.
    """
    if "sora" in _mas_cache:
        return _mas_cache["sora"]
    _mas_cache["sora"] = _fetch_mas_sora_live()
    return _mas_cache["sora"]


def _fetch_mas_sora_live() -> dict[str, Any]:
    url = "https://eservices.mas.gov.sg/api/action/datastore/search.json?resource_id=9a0bf149-308c-4bd2-832d-76c8e6cb47ed&limit=5&sort=end_of_day%20desc"
    reason = "MAS open API returned no SORA records"
    try:
        with httpx.Client(verify=shared_tls_context(), timeout=1.0, headers=_HTTP_HEADERS) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                reason = f"MAS open API answered HTTP {resp.status_code}"
            elif "json" not in resp.headers.get("content-type", ""):
                reason = "MAS open API is serving its maintenance page"
            else:
                records = resp.json().get("result", {}).get("records", [])
                if records and records[0].get("sora"):
                    rec = records[0]
                    return {"sora_pct": round(float(rec["sora"]), 3), "as_of": rec.get("end_of_day"),
                            "source": "MAS Open API", "reason": None}
    except Exception as exc:
        logger.debug("MAS SORA fetch failed: %s", exc)
        reason = f"MAS open API request failed: {type(exc).__name__}"
    return {"sora_pct": None, "as_of": None, "source": "MAS Open API", "reason": reason}


BI_RATE_URL = "https://www.bi.go.id/id/statistik/indikator/bi-rate.aspx"
# Entered by hand from BI's BI-Rate table (read 8 Dec 2026). Served, labelled "manual", only when the page cannot
# be read; update it after each RDG decision.
BI_RATE_MANUAL = {
    "value_pct": 6.00,
    "as_of": "2026-11-18",
    "source_url": "https://www.bi.go.id/id/publikasi/ruang-media/news-release/Pages/sp_2825426.aspx",
}
_ID_MONTHS = {m: i for i, m in enumerate(
    ("januari", "februari", "maret", "april", "mei", "juni", "juli", "agustus", "september", "oktober",
     "november", "desember"), start=1)}
_BI_ROW = re.compile(r"<tbody>.*?<td[^>]*>\s*(\d{1,2}) (\w+) (\d{4})\s*</td>\s*<td[^>]*>\s*([\d.,]+)\s*%", re.S)


def _fetch_bi_rate() -> dict[str, Any]:
    """BI-Rate from the latest row of Bank Indonesia's own BI-Rate table (D3); the hand-entered rate if unreadable."""
    try:
        with httpx.Client(verify=shared_tls_context(), timeout=6.0, headers=_HTTP_HEADERS) as client:
            resp = client.get(BI_RATE_URL)
        m = _BI_ROW.search(resp.text) if resp.status_code == 200 else None
        if m:
            day, month, year, value = m.groups()
            as_of = date(int(year), _ID_MONTHS[month.lower()], int(day)).isoformat()
            return {"value_pct": float(value.replace(",", ".")), "as_of": as_of, "source": "Bank Indonesia",
                    "source_url": BI_RATE_URL, "status": "connected", "reason": None}
        reason = f"BI-Rate table not found (HTTP {resp.status_code})"
    except Exception as exc:
        logger.debug("BI-Rate fetch failed: %s", exc)
        reason = f"BI-Rate page request failed: {type(exc).__name__}"
    return {**BI_RATE_MANUAL, "source": "Bank Indonesia (entered by hand)", "status": "manual", "reason": reason}


def _fetch_world_bank_cpi() -> list[dict[str, Any]]:
    """Fetch latest annual CPI inflation (%) from World Bank API for US, SG, ID, JP."""
    url = "https://api.worldbank.org/v2/country/USA;SGP;IDN;JPN/indicator/FP.CPI.TOTL.ZG?format=json&mrv=2"
    labels = {"USA": "US CPI (Annual)", "SGP": "Singapore CPI (Annual)", "IDN": "Indonesia CPI (Annual)", "JPN": "Japan CPI (Annual)"}
    results: dict[str, dict[str, Any]] = {}
    try:
        with httpx.Client(verify=shared_tls_context(), timeout=6.0, headers=_HTTP_HEADERS) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                payload = resp.json()
                rows = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
                for row in rows:
                    iso = row.get("countryiso3code")
                    val = row.get("value")
                    yr = row.get("date")
                    if iso in labels and val is not None and iso not in results:
                        results[iso] = {
                            "country": iso,
                            "label": labels[iso],
                            "cpi_pct": round(float(val), 2),
                            "period": yr,
                            "source": "World Bank",
                        }
    except Exception as exc:
        logger.debug("World Bank CPI fetch failed: %s", exc)
    return [results[k] for k in ("USA", "SGP", "IDN", "JPN") if k in results]


_CPI_COUNTRY = {"US": "USA", "SGX": "SGP", "IDX": "IDN"}
# FX cards come from the FX service (D4), its one home, with its source and time.
_MACRO_PAIRS = {
    "GLOBAL": ["USD/SGD", "USD/IDR", "SGD/IDR", "USD/JPY"],
    "US": ["EUR/USD", "USD/JPY"],
    "SGX": ["USD/SGD", "SGD/IDR"],
    "IDX": ["USD/IDR", "SGD/IDR"],
}

# Futures shown on the Global macro page: (ticker, name, Indonesian name, unit).
_COMMODITIES = [
    ("BZ=F", "Brent crude", "Minyak Brent", "$/bbl"),
    ("CL=F", "WTI crude", "Minyak WTI", "$/bbl"),
    ("GC=F", "Gold", "Emas", "$/oz"),
    ("HG=F", "Copper", "Tembaga", "$/lb"),
]


def _fx_rows(market: str) -> list[dict[str, Any]]:
    snap = fx.snapshot()
    by_pair = {p["pair"]: p for p in snap["pairs"]}
    return [
        {
            "pair": pair,
            "rate": by_pair[pair]["rate"],
            "change_percent": by_pair[pair]["change_percent"],
            "as_of": by_pair[pair]["as_of"],
            "source": snap["source"],
            "status": by_pair[pair]["status"],
            "reason": by_pair[pair]["reason"],
        }
        for pair in _MACRO_PAIRS[market]
    ]


def _commodity_rows(quotes: list[Any]) -> list[dict[str, Any]]:
    by = {q.ticker.upper(): q for q in quotes}
    rows = []
    for ticker, name, name_id, unit in _COMMODITIES:
        q = by.get(ticker)
        rows.append({
            "ticker": ticker,
            "name": name,
            "name_id": name_id,
            "unit": unit,
            "price": q.current_price if q else None,
            "change_percent": q.change_percent if q else None,
            "as_of": q.as_of if q else None,
            "source": "Yahoo Finance",
            "status": "ok" if q else "not_connected",
            "reason": None if q else "Yahoo Finance sent no quote for this contract",
        })
    return rows


def _fetch_fed_target_upper() -> dict[str, Any] | None:
    """Upper bound of the Fed funds target range, published with the NY Fed's daily EFFR."""
    url = "https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json"
    try:
        with httpx.Client(verify=shared_tls_context(), timeout=6.0, headers=_HTTP_HEADERS) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                rows = resp.json().get("refRates") or []
                if rows and rows[0].get("targetRateTo") is not None:
                    return {"value_pct": round(float(rows[0]["targetRateTo"]), 2), "as_of": rows[0].get("effectiveDate")}
    except Exception as exc:
        logger.debug("NY Fed target range fetch failed: %s", exc)
    return None


def _central_banks(
    markets: tuple[str, ...], fed: dict[str, Any] | None, mas: dict[str, Any] | None, bi: dict[str, Any] | None
) -> list[dict[str, Any]]:
    """Policy-rate rows per market: connected, manual (entered by hand, with source and date) or not_connected."""
    rows: list[dict[str, Any]] = []
    if "US" in markets:
        rows.append({
            "market": "US",
            "bank": "Federal Reserve",
            "indicator": "Fed funds target (upper bound)",
            "value_pct": fed["value_pct"] if fed else None,
            "as_of": fed["as_of"] if fed else None,
            "source": "NY Fed (EFFR target range)",
            "status": "connected" if fed else "not_connected",
            "reason": None if fed else "NY Fed rates API did not answer",
        })
    if "SGX" in markets:
        sora = mas.get("sora_pct") if mas else None
        rows.append({
            "market": "SGX",
            "bank": "MAS",
            "indicator": "SORA overnight (MAS steers the S$NEER band, not a policy rate)",
            "value_pct": sora,
            "as_of": mas.get("as_of") if mas else None,
            "source": "MAS Open API",
            "status": "connected" if sora is not None else "not_connected",
            "reason": mas.get("reason") if mas else None,
        })
    if "IDX" in markets:
        rows.append({
            "market": "IDX",
            "bank": "Bank Indonesia",
            "indicator": "BI-Rate",
            "value_pct": bi["value_pct"] if bi else None,
            "as_of": bi["as_of"] if bi else None,
            "source": bi["source"] if bi else None,
            "status": bi["status"] if bi else "not_connected",
            "reason": bi["reason"] if bi else None,
        })
    return rows


def get_live_macro_data(market: MarketParam = "GLOBAL") -> dict[str, Any]:
    """Live macro scoped to a market layer: US Treasury curve, MAS SORA, World Bank CPI, central banks and FX."""
    if market in _macro_cache:
        return _macro_cache[market]

    from app.services import yahoo_finance as yf_service

    markets = markets_for(market)

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_treasury = pool.submit(_fetch_us_treasury_curve) if "US" in markets else None
        f_fed = pool.submit(_fetch_fed_target_upper) if "US" in markets else None
        f_mas = pool.submit(_fetch_mas_sora) if "SGX" in markets else None
        f_bi = pool.submit(_fetch_bi_rate) if "IDX" in markets else None
        f_cpi = pool.submit(_fetch_world_bank_cpi)
        f_fx = pool.submit(_fx_rows, market)
        f_com = pool.submit(yf_service.get_batch_quotes, [c[0] for c in _COMMODITIES]) if market == "GLOBAL" else None

        treasury = f_treasury.result() if f_treasury else None
        fed = f_fed.result() if f_fed else None
        mas = f_mas.result() if f_mas else None
        bi = f_bi.result() if f_bi else None
        cpi = f_cpi.result()
        fx_rows = f_fx.result()
        commodities = _commodity_rows(f_com.result()) if f_com else []

    if market != "GLOBAL":
        cpi = [c for c in cpi if c.get("country") == _CPI_COUNTRY[market]]

    data = {
        "as_of": datetime.now(UTC).isoformat(),
        "market": market,
        "treasury": treasury,
        "mas": mas,
        "inflation": cpi,
        "central_banks": _central_banks(markets, fed, mas, bi),
        "fx": fx_rows,
        "commodities": commodities,
    }
    _macro_cache[market] = data
    return data


def _strip_publisher(title: str, source: str) -> str:
    """P10: feeds such as Google News end each title with " - Publisher"; the publisher is already in `source`."""
    for sep in (" - ", " | ", " — "):
        suffix = f"{sep}{source}"
        if source and title.endswith(suffix):
            return title[: -len(suffix)].rstrip()
    return title


_TAG_WORDS = {
    # Whole words only: "AI" must not match SAID or MAIN, "RATE" not CORPORATE, "MAS" not CHRISTMAS.
    "TECH": re.compile(r"\b(NVDA|NVIDIA|AAPL|APPLE|MSFT|MICROSOFT|AI|TECH|TECHNOLOGY)\b"),
    "MACRO": re.compile(r"\b(FED|FOMC|RATES?|INFLATION|CPI|TREASURY|TREASURIES|YIELDS?|BI-RATE)\b"),
    "ASIA": re.compile(r"\b(INDONESIA|INDONESIAN|IHSG|IDX|BI-RATE|RUPIAH|SINGAPORE|SGX|MAS)\b"),
}


def _news_tags(title: str, default_tag: str) -> list[str]:
    t_upper = title.upper()
    return [default_tag] + [tag for tag, words in _TAG_WORDS.items() if tag != default_tag and words.search(t_upper)]


def _parse_rss_feed(url: str, default_source: str, default_tag: str, market: str = "US") -> list[dict[str, Any]]:
    """Parse an RSS 2.0 XML feed into normalized headline items. A feed that does not answer raises, so the
    caller can name it instead of quietly leaving its headlines out."""
    items: list[dict[str, Any]] = []
    with httpx.Client(verify=shared_tls_context(), timeout=6.0, follow_redirects=True, headers=_HTTP_HEADERS) as client:
        resp = client.get(url)
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}")
    root = ET.fromstring(resp.text)
    for el in root.findall(".//item")[:15]:
        title = (el.findtext("title") or "").strip()
        link = (el.findtext("link") or "").strip()
        pub_raw = (el.findtext("pubDate") or "").strip()
        src_el = el.find("source")
        source = (src_el.text.strip() if src_el is not None and src_el.text else default_source)

        title = _strip_publisher(title, source)
        if not title or not link:
            continue

        pub_iso: str | None = None  # an undated headline gets no made-up time
        pub_display = ""
        if pub_raw:
            try:
                dt = parsedate_to_datetime(pub_raw)
                pub_iso = dt.astimezone(UTC).isoformat()
                pub_display = dt.astimezone(ZoneInfo("Asia/Singapore")).strftime("%d %b · %H:%M SGT")
            except Exception:
                pass

        items.append({
            "title": title,
            "link": link,
            "source": source,
            "published_at": pub_iso,
            "published_display": pub_display,
            "tags": _news_tags(title, default_tag),
            "market": market,
        })
    return items


_NEWS_FEEDS: dict[str, list[tuple[str, str, str]]] = {
    "US": [
        ("https://feeds.finance.yahoo.com/rss/2.0/headline?s=NVDA,AAPL,MSFT,AMZN,^GSPC&region=US&lang=en-US", "Yahoo Finance", "MARKETS"),
        ("https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664", "CNBC", "MARKETS"),
    ],
    "SGX": [
        ("https://news.google.com/rss/search?q=(SGX+OR+%22Straits+Times+Index%22+OR+%22MAS+Singapore%22)+stocks&hl=en-SG&gl=SG&ceid=SG:en", "Google News", "MARKETS"),
        # D7: Singapore newsrooms and per-stock headlines for the largest STI names.
        ("https://www.businesstimes.com.sg/rss/companies-markets", "The Business Times", "MARKETS"),
        ("https://www.straitstimes.com/news/business/rss.xml", "The Straits Times", "MARKETS"),
        ("https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6936", "CNA", "MARKETS"),
        ("https://feeds.finance.yahoo.com/rss/2.0/headline?s=D05.SI,O39.SI,U11.SI,Z74.SI,C38U.SI&region=SG&lang=en-SG", "Yahoo Finance", "MARKETS"),
    ],
    "IDX": [
        ("https://news.google.com/rss/search?q=(IHSG+OR+%22Bursa+Efek+Indonesia%22+OR+%22Bank+Indonesia%22)+saham&hl=id&gl=ID&ceid=ID:id", "Google News", "MARKETS"),
        ("https://news.google.com/rss/search?q=(IHSG+OR+%22Jakarta+Composite%22+OR+%22Bank+Indonesia%22)+stocks&hl=en-ID&gl=ID&ceid=ID:en", "Google News", "MARKETS"),
    ],
}


def get_live_news_feed(lens: str = "ALL", market: MarketParam = "GLOBAL") -> dict[str, Any]:
    """Fetch live headlines for a market layer (GLOBAL = all three), optionally narrowed by topic lens."""
    lens = lens.upper()
    cache_key = f"{market}:{lens}"
    if cache_key in _news_cache:
        return _news_cache[cache_key]

    feeds = [(url, src, tag, m) for m in markets_for(market) for url, src, tag in _NEWS_FEEDS[m]]

    all_items: list[dict[str, Any]] = []
    unavailable: list[dict[str, str]] = []
    with ThreadPoolExecutor(max_workers=len(feeds)) as pool:
        futures = [(pool.submit(_parse_rss_feed, url, src, tag, m), src, m) for url, src, tag, m in feeds]
        for f, src, m in futures:
            try:
                all_items.extend(f.result())
            except Exception as exc:  # named in the response, not dropped in silence
                logger.info("News feed %s (%s) did not answer: %s", src, m, exc)
                unavailable.append({"source": src, "market": m, "reason": (str(exc) or type(exc).__name__)[:120]})

    # Deduplicate by title and sort newest first
    seen_titles: set[str] = set()
    unique_items: list[dict[str, Any]] = []
    for item in sorted(all_items, key=lambda x: (x["published_at"] is not None, x["published_at"] or ""), reverse=True):
        key = item["title"].lower()
        if key in seen_titles:
            continue
        seen_titles.add(key)
        unique_items.append(item)

    if lens != "ALL":
        filtered = [i for i in unique_items if lens in i["tags"]]
    else:
        filtered = unique_items

    result = {
        "as_of": datetime.now(UTC).isoformat(),
        "lens": lens,
        "market": market,
        "count": len(filtered[:30]),
        "articles": filtered[:30],
        "unavailable_feeds": unavailable,
    }
    _news_cache[cache_key] = result
    return result


def _today_sgt() -> date:
    return datetime.now(ZoneInfo("Asia/Singapore")).date()


def _fetch_ticker_calendar(sym: str, market: str) -> list[dict[str, Any]]:
    """Upcoming earnings and ex-dividend dates from Yahoo (B3), for a ticker of the given market's list.

    Yahoo does not say whether the company has confirmed a date, so every Yahoo date is EST.; past dates drop out.
    """
    events: list[dict[str, Any]] = []
    today = _today_sgt()
    try:
        cal = yf.Ticker(sym).calendar or {}
        if not isinstance(cal, dict):
            return events

        # Earnings Dates
        e_dates = cal.get("Earnings Date") or []
        if not isinstance(e_dates, list):
            e_dates = [e_dates]
        for d in e_dates[:1]:
            ev_date = d.date() if isinstance(d, datetime) else d
            if isinstance(ev_date, date):
                delta = (ev_date - today).days
                if delta >= 0:
                    eps_avg = cal.get("Earnings Average")
                    eps_str = f" (Est. EPS {eps_avg:.2f})" if isinstance(eps_avg, (int, float)) else ""
                    events.append({
                        "date_iso": ev_date.isoformat(),
                        "datetime_iso": None,  # Yahoo gives a day, not a time
                        "date_label": ev_date.strftime("%a %d %b").upper(),
                        "days_away": delta,
                        "market": market,
                        "type": "EARNINGS",
                        "ticker": sym,
                        "event": f"{sym} Earnings Release{eps_str}",
                        "status": "EST.",
                        "source": "Yahoo Finance",
                    })

        # Ex-Dividend Date
        ex_d = cal.get("Ex-Dividend Date")
        if isinstance(ex_d, datetime):
            ex_d = ex_d.date()
        if isinstance(ex_d, date):
            delta = (ex_d - today).days
            if delta >= 0:
                events.append({
                    "date_iso": ex_d.isoformat(),
                    "datetime_iso": None,
                    "date_label": ex_d.strftime("%a %d %b").upper(),
                    "days_away": delta,
                    "market": market,
                    "type": "DIVIDEND",
                    "ticker": sym,
                    "event": f"{sym} Ex-Dividend Date",
                    "status": "EST.",
                    "source": "Yahoo Finance",
                })
    except Exception as exc:
        logger.debug("Calendar fetch failed for %s: %s", sym, exc)
    return events


def _holiday_events(markets: tuple[str, ...], today: date) -> list[dict[str, Any]]:
    """Exchange holidays from the market profiles (their one home), on or after today."""
    from app.services import market_profiles

    rows = []
    for m in markets:
        for h in market_profiles.holidays(m):
            day = date.fromisoformat(h["date"])
            if day < today:
                continue
            source, _, url = h["source"].partition(": https://")
            rows.append({
                "date_iso": h["date"],
                "datetime_iso": None,
                "date_label": day.strftime("%a %d %b").upper(),
                "days_away": (day - today).days,
                "market": m,
                "type": "HOLIDAY",
                "ticker": None,
                "event": f"{m} closed: {h['name']}",
                "status": "CONFIRMED",
                "source": source,
                "source_url": f"https://{url}" if url else None,
            })
    return rows


def get_live_calendar_events(market: MarketParam = "GLOBAL") -> dict[str, Any]:
    """Quarter tracker plus upcoming earnings, ex-dividend and macro events (D2) for a market layer."""
    if market in _calendar_cache:
        return _calendar_cache[market]

    now_sgt = datetime.now(ZoneInfo("Asia/Singapore"))
    today = _today_sgt()
    q_num = ((today.month - 1) // 3) + 1
    q_start_month = (q_num - 1) * 3 + 1
    q_start = date(today.year, q_start_month, 1)
    if q_num == 4:
        q_end = date(today.year, 12, 31)
    else:
        q_end = date(today.year, q_start_month + 3, 1) - (date(today.year, 1, 2) - date(today.year, 1, 1))
    total_days = (q_end - q_start).days + 1
    day_of_q = (today - q_start).days + 1
    days_left = (q_end - today).days

    # Bound yfinance calls: 10 names for one market, 6 per market for Global.
    per_market = 6 if market == "GLOBAL" else 10
    watched = [(t, m) for m in markets_for(market) for t in tickers_for(m)[:per_market]]
    events: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for res in pool.map(lambda tm: _fetch_ticker_calendar(*tm), watched):
            events.extend(res)
    events.extend(macro_calendar.upcoming(tuple(markets_for(market)), today))
    events.extend(_holiday_events(markets_for(market), today))

    events.sort(key=lambda e: e["date_iso"])

    data = {
        "as_of": now_sgt.isoformat(),
        "quarter_tracker": {
            "quarter_label": f"Q{q_num} {today.year}",
            "day_of_quarter": day_of_q,
            "total_days": total_days,
            "days_left": days_left,
            "progress_pct": round((day_of_q / total_days) * 100),
        },
        "market": market,
        "events": events,
    }
    _calendar_cache[market] = data
    return data


_TREND_UNIVERSES: dict[str, list[tuple[str, str]]] = {
    "GLOBAL": [
        ("CSPX.L", "S&P 500 UCITS (CSPX.L)"),
        ("VWRA.L", "All-World UCITS (VWRA.L)"),
        ("QQQ", "Nasdaq 100 (QQQ)"),
        ("ES3.SI", "STI ETF (ES3.SI)"),
        ("GC=F", "Gold Futures (GC=F)"),
    ],
    "US": [
        ("SPY", "S&P 500 (SPY)"),
        ("QQQ", "Nasdaq 100 (QQQ)"),
        ("DIA", "Dow Jones (DIA)"),
    ],
    "SGX": [
        ("^STI", "Straits Times Index (^STI)"),
        ("ES3.SI", "SPDR STI ETF (ES3.SI)"),
        ("G3B.SI", "Nikko AM STI ETF (G3B.SI)"),
    ],
    "IDX": [
        ("^JKSE", "Jakarta Composite (^JKSE)"),
        ("^JKLQ45", "LQ45 (^JKLQ45)"),
        ("EIDO", "iShares MSCI Indonesia (EIDO)"),
    ],
}


def get_live_models_overview(base_currency: str = "USD", market: MarketParam = "GLOBAL") -> dict[str, Any]:
    """Live 10-Month SMA trend signals for a market layer plus portfolio concentration/stress tests."""
    currency = base_currency.upper()
    cache_key = f"{market}:{currency}"
    if cache_key in _models_cache:
        return _models_cache[cache_key]

    from app.services import portfolio_engine

    trend_universe = _TREND_UNIVERSES[market]

    def _compute_10m_signal(item: tuple[str, str]) -> dict[str, Any]:
        sym, label = item
        try:
            hist = yf.Ticker(sym).history(period="1y", interval="1mo")
            closes = hist["Close"].dropna()
            if len(closes) >= 10:
                latest_close = round(float(closes.iloc[-1]), 2)
                sma_10m = round(float(closes.tail(10).mean()), 2)
                diff_pct = round(((latest_close - sma_10m) / sma_10m) * 100, 2) if sma_10m > 0 else 0.0
                return {
                    "ticker": sym,
                    "asset": label,
                    "month_end": latest_close,
                    "sma_10m": sma_10m,
                    "distance_pct": diff_pct,
                    "signal": "HOLD" if latest_close >= sma_10m else "CASH",
                }
        except Exception as exc:
            logger.debug("10M trend signal failed for %s: %s", sym, exc)
        return {
            "ticker": sym,
            "asset": label,
            "month_end": None,
            "sma_10m": None,
            "distance_pct": None,
            "signal": "UNAVAILABLE",
        }

    with ThreadPoolExecutor(max_workers=len(trend_universe)) as pool:
        trend_signals = list(pool.map(_compute_10m_signal, trend_universe))

    result = {
        "as_of": datetime.now(UTC).isoformat(),
        "market": market,
        "base_currency": currency,
        "trend_signals": trend_signals,
    }
    # B10: a market tab works on that market's slice of the portfolio as a portfolio of its own; Global on all of it.
    holdings = [
        h for h in portfolio_engine.DEFAULT_INSTITUTIONAL_PORTFOLIO
        if market == "GLOBAL" or portfolio_engine.market_of_holding(h) == market
    ]
    if not holdings:
        result.update(
            total_value_base=None,
            concentration=None,
            stress_tests=[],
            portfolio_status={"status": "not_connected", "reason": f"The portfolio has no {market} holdings"},
        )
        _models_cache[cache_key] = result
        return result
    try:
        # Live portfolio concentration & first-order stress tests
        analysis = portfolio_engine.analyze_portfolio(holdings=holdings, base_currency=currency)
        listed = {h.holding.ticker: portfolio_engine.market_of_holding(h.holding) for h in analysis.holdings}
        sorted_holdings = sorted(analysis.holdings, key=lambda h: h.weight_percent, reverse=True)
        top3 = sorted_holdings[:3]
        top3_pct = round(sum(h.weight_percent for h in top3), 1)
        largest = sorted_holdings[0] if sorted_holdings else None

        usd_weight = analysis.allocation.by_currency.get("USD", 0.0)
        us_tech_weight = sum(
            h.weight_percent for h in analysis.holdings
            if listed[h.holding.ticker] == "US" and (h.holding.sector or "") == "Technology"
        )
        sg_bank_weight = sum(
            h.weight_percent for h in analysis.holdings
            if listed[h.holding.ticker] == "SGX" and "Financial" in (h.holding.sector or "")
        )
        idx_weight = sum(
            h.weight_percent for h in analysis.holdings
            if listed[h.holding.ticker] == "IDX"
        )

        total_val = analysis.total_value_base
        stress_tests = [
            {
                "scenario": "USD falls 5% vs base",
                "market": "US",
                "hits": f"USD exposure ({usd_weight:.1f}%)",
                "portfolio_pct": round(-0.05 * usd_weight, 2),
                "impact_base": round(-0.05 * (usd_weight / 100.0) * total_val, 2),
            },
            {
                "scenario": "US Tech falls 20%",
                "market": "US",
                "hits": f"US Tech holdings ({us_tech_weight:.1f}%)",
                "portfolio_pct": round(-0.20 * us_tech_weight, 2),
                "impact_base": round(-0.20 * (us_tech_weight / 100.0) * total_val, 2),
            },
            {
                "scenario": "SGX Banks fall 15%",
                "market": "SGX",
                "hits": f"SGX Financials ({sg_bank_weight:.1f}%)",
                "portfolio_pct": round(-0.15 * sg_bank_weight, 2),
                "impact_base": round(-0.15 * (sg_bank_weight / 100.0) * total_val, 2),
            },
            {
                "scenario": "IDX Equities fall 15%",
                "market": "IDX",
                "hits": f"IDX exposure ({idx_weight:.1f}%)",
                "portfolio_pct": round(-0.15 * idx_weight, 2),
                "impact_base": round(-0.15 * (idx_weight / 100.0) * total_val, 2),
            },
        ]

        if market != "GLOBAL":
            stress_tests = [t for t in stress_tests if t["market"] == market]

    except FXUnavailable as exc:
        # Portfolio figures need FX; without it they are not connected, never converted 1:1.
        result.update(
            total_value_base=None,
            concentration=None,
            stress_tests=[],
            portfolio_status={"status": "not_connected", "reason": str(exc)},
        )
    else:
        result.update(
            total_value_base=analysis.total_value_base,
            concentration={
                "top3_pct": top3_pct,
                "top3_tickers": [h.holding.ticker for h in top3],
                "largest_ticker": largest.holding.ticker if largest else None,
                "largest_pct": largest.weight_percent if largest else 0.0,
                "by_currency": analysis.allocation.by_currency,
            },
            stress_tests=stress_tests,
            portfolio_status={"status": "ok", "reason": None},
        )
    _models_cache[cache_key] = result
    return result
