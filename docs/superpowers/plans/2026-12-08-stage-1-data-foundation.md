# Stage 1: Data foundation — plan

Goal (from #25): every fact about an instrument, a market and a currency has one home in the backend.
Gate: the registry, `/fx` and `/markets` endpoints exist, and every quote shows its source and time.
Leave alone: pages, except to keep them running. One fault ID per commit.

## Decisions (8 Dec)
- D1: results and per-stock news from Yahoo (beta only, see D8); US filings from SEC EDGAR with the contact read from `SEC_USER_AGENT`; SG/ID filings stay "Not connected" until a vendor is chosen.
- Holidays: `exchange_calendars` for NYSE and for SGX/IDX 2026; SGX/IDX 2027 typed in from official announcements, with a source on each date.
- Registry: one Python module in the repo, reviewed through PRs.

## What exists today
- Instruments in two places: `security_master.DEFAULT_SECURITIES` (20 names, ISIN/CIK) and `market_universe.UNIVERSES` (46 names, per-market sector labels). No lot size or tick rule anywhere except IDX logic in `idx_rules`.
- FX in three places: `yahoo_finance.get_live_fx_rates` (typed-in fallback rates), `markets_screen` FX rows (typed-in fallback prices), `data_collector.convert_fx` (triangulates on top of the first).
- Market sessions in `idx_rules.get_market_session_status`: weekdays only, no holidays.

## Order
1. **D5** `app/services/registry.py`: `Instrument(ticker, name, market, currency, type, lot_size, tick_rule, sector, isin, cik)`. Covers the 46 names, the ETFs held (VWRA.L, CSPX.L, ES3.SI, …) and their indexes. `market_universe` and `security_master` read from it. `GET /api/v1/instruments`, `GET /api/v1/instruments/{ticker}`; unknown ticker is 404.
2. **Market profiles** `app/services/market_profiles.py`: per market (US, SGX, IDX, LSE for the London ETFs) sessions in local time and converted to SGT for a given date, holidays 2026–27 with source, settlement cycle, price-limit rules. `GET /api/v1/markets`, `GET /api/v1/markets/{code}`. Session status honours holidays.
3. **D4** `app/services/fx.py`: one snapshot of USD rates (source, as-of per rate, status); cross rates derived from it; no typed-in fallback (a missing rate is `not_connected` with a reason). `GET /api/v1/fx`; `/market/fx`, `/market/convert` and the stream reuse it.
4. **D6** quotes gain `source`, `as_of`, `feed_type` (`live` | `delayed` | `close`) from Yahoo's `quoteSourceName`, `regularMarketTime`, `marketState` and `exchangeDataDelayedBy`.
5. **D7** more Singapore names in the registry universe and more Singapore news sources.
6. **D1** `GET /api/v1/stocks/{t}/results`, `/news`, `/filings`, each `{status, source, as_of, items}`.
7. **D2** macro calendar source list (central-bank and statistics release schedules) with a source per event.
8. **D3** BI-Rate and SORA: live source if one answers, otherwise entered by hand with source and date.

Each step: failing test first, then code, full backend suite + ruff, frontend tsc/vitest to prove pages still run.
