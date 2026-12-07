# Rebuild TetraHedge layer by layer (39 faults, stages 0–5)

## Why

The data underneath is fine: prices, history, movers, screener and news come back correct for US, SGX and IDX, each in its own market and currency. The faults sit in what is built on top of that data, and they come down to three causes:

1. **Values typed into the code instead of connected.** NVIDIA's results, news and filings appear on every stock page (DBS, BCA and others). "+2.3 PTS", "VWRA +6.1%" and the sleeve bars on Portfolio are typed in. The API returns fixed risk figures (beta 1.04, vol 14.8%) and marks every calendar event CONFIRMED.
2. **The same fact kept in two places.** The browser keeps its own fallback FX rates (USD/IDR 15,950) and uses them when the stream is quiet, so BBCA showed S$0.51 instead of about S$0.43. Market hours are also worked out in the browser, with no holidays.
3. **Things open that shouldn't be.** Models trend signals and portfolio holdings are served without a login, admin login is linked publicly, and the login token is sent in the stream URL.

This is why fixing one thing keeps breaking another. Instead of fixing everything at once, we rebuild **one layer at a time, from the bottom up**, and each stage's gate must pass before the next stage starts.

Source: *TetraHedge: layer-by-layer review and rebuild plan* (6 Dec 2026). The fault IDs below come from that document.

## Layers

| Layer | What it is | Faults |
|---|---|---|
| 0 | Access and security (cuts across all layers) | A1–A4, S6 |
| 1 | Data sources (Yahoo, US Treasury, NY Fed, World Bank, MAS, RSS) | D1–D3, D7, D8 |
| 2 | API (FastAPI, `/api/v1`) | D4–D6, B1–B10, P10 |
| 3 | Shared browser logic (API calls, markets, hours, FX, formatting) | S1–S5 |
| 4 | Pages | P1–P9, P11 |

## Working rules (from Stage 0 onwards)

1. **One stage at a time.** A stage's gate must pass before the next one starts. In Stage 4, finish one page before starting the next.
2. **One fault per change.** Each PR or commit fixes one fault ID and names it, for example `B1: 7-day change from history`.
3. **Staging first.** Every change goes to staging; production gets it only after the smoke test passes there.
4. **Six-ticker smoke test.** Open AAPL, NVDA, D05.SI, ES3.SI, BBCA.JK and GOTO.JK on every page that shows them. Check four things: the right company name, a currency symbol that matches the listing, no other company's text, and no console errors.
5. **Contract tests.** Generate the frontend types from FastAPI's OpenAPI schema, so a renamed field breaks the build, not a page.
6. **No silent fallbacks.** A missing value shows "Not connected" with the reason, never a typed-in number or a stale default.
7. **One home per fact.** Instruments, FX rates, market hours and caps are worked out once, in the API. The browser only displays them.
8. **Hide, don't fake.** Unfinished blocks sit behind a switch, turned off, until their data is real.

---

## Stage 0: Lock down and hide (7–11 Dec) · gate 11 Dec

Make the live site honest and safe while the real fixes happen. Hiding a block is quick; fixing it properly comes later.

- [x] **A1** Put `/market/models` and the Models tab behind sign-in (currently serves trend signals and portfolio totals without a login)
- [x] **A2** Remove the admin links from the header menu and sign-in page; move admin login to an unlisted path with two-factor login *(`/ops/sign-in` + authenticator code; set `ADMIN_TOTP_SECRET`)*
- [x] **A3** Require a login to read or change holdings, or give each visitor a private copy of the sample (no-login requests currently share `ws:default`)
- [x] **A4** Stop sending the login token in the stream URL
- [x] **P1** Hide the typed-in blocks on the stock page (results, revenue guide, dividend, filings, news, next earnings) and show "Not connected yet"
- [x] **P2** Remove the 124.5–243.37 fallback; show a dash when the API sends no 52-week range
- [x] **P4** Hide "+2.3 PTS", "Benchmark VWRA +6.1%" and the sleeve bars
- [x] **P5** Label the demo holdings "Sample" instead of "Cloud synced"
- [ ] Set up a staging site and the six-ticker smoke test *(smoke test done: `scripts/smoke_test.py`; staging site still to do)*

**Done when:** no NVIDIA text appears on any other stock's page; `/market/models` returns 401 without a login; the smoke test runs on every deploy.
**Leave alone:** data sources, API maths, page layouts.

## Stage 1: Data foundation (14–24 Dec) · gate 24 Dec

Give every fact about an instrument, a market and a currency one home in the backend.

- [ ] **D5** Instrument registry: ticker, market, listing currency, type (stock, ETF, index), lot size, tick rule and sector. Cover the 46 names, the ETFs held and London listings.
- [ ] Market profiles served from the API: sessions in SGT, 2026–27 holidays, settlement and price-limit rules
- [ ] **D4** One FX service that returns a snapshot with source and time, and derives cross rates from it
- [ ] **D6** Add source, as-of time and feed type (live, delayed, close) to every quote
- [ ] **D1** Choose and connect sources for SG and ID results, filings and per-stock news, and connect US filings
- [ ] **D2** Choose calendar sources (macro events) and exchange holiday sources
- [ ] **D3** Connect BI-Rate and SORA, or enter them by hand with source and date (MAS API is down)
- [ ] **D7** Add Singapore names to the universe and more Singapore news sources (15 headlines, newest from 3 Dec)

**Done when:** the registry, `/fx` and `/markets` endpoints exist, and every quote shows its source and time.
**Leave alone:** pages, except to keep them running.

## Stage 2: API fixes (28 Dec – 8 Jan) · gate 8 Jan

Every number the API returns is either real or empty, never a placeholder.

- [ ] **B1** Work out 7-day change from history, not the 2-point sparkline (7-day change currently equals 1-day change)
- [ ] **B2** Return the SGX tick size from the registry's tick rule (currently empty)
- [ ] **B3** Mark calendar events EST. until confirmed, drop past events, send ISO times
- [ ] **B4** Calculate risk and benchmark returns from price history, or return empty values (currently constants, identical for any portfolio)
- [ ] **B5** Apply concentration caps to single stocks only (they currently fire on VWRA and ES3)
- [ ] **B6** Always run portfolio maths on the whole portfolio, with an optional market filter for display (ES3 shows 16% on the SGX tab, 9% overall)
- [ ] **B7** Weight sectors by market cap within each market
- [ ] **B8** Limit search to primary US, SGX and IDX listings (no HK warrants, US ADRs or foreign lines)
- [ ] **B9** Cache MAS with a 1 s timeout (Global and SGX macro take 6.4 s) and fail fast on unknown tickers (5.7 s today)
- [ ] **B10** Models uses the market's slice, not the whole portfolio, on every market tab
- [ ] **P10** Strip the source name from news headlines

**Done when:** contract tests pass for every endpoint; changing the portfolio changes every portfolio figure; warm responses come back in under 1 s.
**Leave alone:** page layouts.

## Stage 3: Shared browser logic (11–15 Jan) · gate 15 Jan

The browser only displays; it stops keeping its own copies of facts.

- [ ] **S1** Delete the typed-in FX rates and use `/fx`; show a gap when it fails (BCA cap showed S$63.23B instead of about S$52.7B)
- [ ] **S2** Take market hours and holidays from `/markets`
- [ ] **S3** Look up each ticker's market in the registry instead of guessing from the suffix (VWRA.L and CSPX.L currently map to no market)
- [ ] **S4** Serve the default watchlist from the API, including Singapore names
- [ ] **S5** Put all number formatting in one module: Rp 6,100; S$0.515 under S$1; bare tickers in event lists
- [ ] **S6** Read the user's role from `/auth/me`, not browser storage

**Done when:** a search of the frontend code finds no typed-in exchange rates, tickers, market hours or sample numbers.

## Stage 4: Pages, one at a time (18 Jan – 6 Feb)

Rebuild each page on the clean layers below it, in this order:

- [ ] 1. **Stock page.** Wire each hidden block to its Stage 1 source or keep it marked "Not connected"; show one price, in the listing currency (**P1**, **P3**, **P8**)
- [ ] 2. **Portfolio.** Every figure from `/portfolio/analyze`; the sleeves from the Group model (**P4**)
- [ ] 3. **Global overview.** Lit session bars with no words, on one SGT ruler (**P6**)
- [ ] 4. **Market tabs.** Overview, Movers, Map (tiles sized by market cap), Sectors and Screener (**P7**)
- [ ] 5. **Watchlist**, then Calendar, News and Macro
- [ ] 6. Market-tab copies of Portfolio, Watchlist and Macro become filtered views of the Global data; Models becomes Group-only (**P9**)

**Done when:** each page passes the smoke test and is signed off. Pages 1–3 by 30 Jan; pages 4–6 by 6 Feb.

## Stage 5: Finish and grow (from 9 Feb)

- [ ] **P11** Rebrand from StockPulse to TetraHedge
- [ ] **D8** Commercial data licences before any paid tier (Yahoo, yfinance and Google News are fine for beta only)
- [ ] Security review of the whole site
- [ ] Then new features: TradingView charts, the paper-trade ticket, paid tiers

---

## Open questions

1. Do the endpoints that change data (adding, deleting or resetting holdings, syncing the watchlist, alerts) require a login? If not, does a request without one write to the shared `ws:default` workspace?
2. Does the live-price stream send FX rates when it connects, or only when they change? Over the weekend it sent nothing in 6 s, so the browser fell back to typed-in rates.
3. Where is the FastAPI backend hosted, and can it hold a streaming connection open?
4. Is there a staging site or any automated testing today?
5. For SG and ID results and filings, do we read SGXNet and IDX disclosures directly or buy from a vendor?
6. Should the instrument registry live in the same database as holdings and watchlists?
7. Is the 46-name universe a deliberate limit for now, or left over from early testing?

## Schedule note

This moves the end of Roadmap v3's Phase 0 from 31 Dec to 8 Jan, and its Phase 1 page work into late January. The fund's track record starts on 1 Jan, before the portfolio page is rebuilt, so log January from broker exports, not from the site.
