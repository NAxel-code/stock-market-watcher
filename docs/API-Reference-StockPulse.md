# TetraHedge — External & Internal API Reference

This document lists every external data source and internal backend API endpoint actively used by **TetraHedge** under the pure Stock Watcher architecture (zero paid API keys required).

---

## 1. External Data APIs & Live Feeds (Zero-API-Key)

All upstream data feeds are fetched and cached server-side by the FastAPI backend so clients never expose credentials or hit browser CORS limits.

| Provider / Source | Endpoint / Interface | Used For (Features & Pages) | Cache / Refresh |
| :--- | :--- | :--- | :--- |
| **Yahoo Finance (`yfinance`)** | Python `yfinance` library (`Ticker`, `download`, quotes & `.calendar`) | Real-time & batch stock quotes, symbol search, OHLCV history (`1d`–`5y`), 7-day sparklines, multi-horizon returns, 52W peak distance, FX cross-rates (`USDSGD=X`, `USDIDR=X`, `USDJPY=X`, `DX-Y.NYB`, `SGDIDR=X`, `EURUSD=X`), benchmark indices (`^GSPC`, `^IXIC`, `^DJI`, `^JKSE`, `^STI`), Technical Desk & 2Y Walk-Forward Backtest, `/map` heatmap, `/calendar` earnings & ex-dividend dates, `/models` 10-Month SMA (`CSPX.L`, `VWRA.L`, `QQQ`, `ES3.SI`, `GC=F`), Treasury fallback yields (`^IRX`, `^FVX`, `^TNX`, `^TYX`), and price alert evaluation | In-memory `TTLCache` (`30s`–`1800s` by endpoint) |
| **US Department of the Treasury** | `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&page&_format=csv` | **`/macro` page**: Official daily US Treasury par yield curve (`1M`, `3M`, `6M`, `1Y`, `2Y`, `5Y`, `10Y`, `30Y`), 1-month yield changes (bps), and `10Y − 2Y` curve spread (falls back to Yahoo Treasury indices if unavailable) | `600s` backend cache / `300s` HTTP cache |
| **Monetary Authority of Singapore (MAS)** | `https://eservices.mas.gov.sg/api/action/datastore/search.json?resource_id=9a0bf149-308c-4bd2-832d-76c8e6cb47ed&limit=5&sort=end_of_day%20desc` | **`/macro` page**: Official live Singapore Overnight Rate Average (**SORA %**) and effective date | `600s` backend cache / `300s` HTTP cache |
| **World Bank Open Data API** | `https://api.worldbank.org/v2/country/USA;SGP;IDN;JPN/indicator/FP.CPI.TOTL.ZG?format=json&mrv=2` | **`/macro` page**: Latest annual **CPI inflation (%)** comparison across United States (`USA`), Singapore (`SGP`), Indonesia (`IDN`), and Japan (`JPN`) | `600s` backend cache / `300s` HTTP cache |
| **Yahoo Finance RSS** | `https://feeds.finance.yahoo.com/rss/2.0/headline?s=NVDA,AAPL,MSFT,AMZN,^GSPC,BBCA.JK,D05.SI&region=US&lang=en-US` | **`/news` page**: Live US & global ticker headlines (`NVDA`, `AAPL`, `MSFT`, `AMZN`, `^GSPC`, `BBCA.JK`, `D05.SI`) | `300s` backend cache / `180s` HTTP cache |
| **CNBC Markets RSS** | `https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664` | **`/news` page**: Live macro, central bank, and global markets headlines | `300s` backend cache / `180s` HTTP cache |
| **Google News RSS (Asia Focus)** | `https://news.google.com/rss/search?q=(IHSG+OR+IDX+OR+SGX+OR+Bank+Indonesia+OR+MAS+Singapore)+stock+market&hl=en-US&gl=US&ceid=US:en` | **`/news` page**: Live regional equity & central bank headlines covering Indonesia (IDX/IHSG/BI) and Singapore (SGX/MAS) | `300s` backend cache / `180s` HTTP cache |

---

## 2. Internal TetraHedge Backend API (`/api/v1/*`)

Defined across [`backend/app/api/v1/`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1) and mounted in [`main.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/main.py).

### 2.1 Stocks & Technical Analysis (`/api/v1/stocks`)
Source: [`stocks.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/stocks.py)

| Method & Path | Purpose / Feature |
| :--- | :--- |
| `GET /api/v1/stocks/search?q=` | Ticker & company search via global Command Palette (`Cmd+K` / `Ctrl+K`) and watchlist lookup |
| `GET /api/v1/stocks/batch?tickers=` | Batch live quotes for Home Terminal cards, Watchlist table, and **`/map`** treemap heatmap (up to 60 tickers) |
| `GET /api/v1/stocks/{ticker}/quote` | Single-stock live quote card, ARA/ARB & IDX tick rules, currency metadata, and 52W/multi-horizon stats on `/stocks/[ticker]` |
| `GET /api/v1/stocks/{ticker}/history?period=` | Historical OHLCV series (`1d`, `1w`, `1m`, `3m`, `1y`) powering TradingView Candlestick/Bar/Area charts, Technical Indicators, and VaR Risk Distribution |
| `GET /api/v1/stocks/{ticker}/desk` | Institutional Technical Desk analysis: Stan Weinstein Stage 0–4, causal swing pivots, VSA, CMF, RSI/MACD/ADX/Stochastic, ATR stops, volatility-scaled targets, 5-pillar evidence scores, and local-benchmark Kalman Beta |
| `GET /api/v1/stocks/{ticker}/backtest?period=&initial_capital=` | Zero-lookahead 2-year walk-forward backtester comparing Technical Desk signals against the stock's local benchmark (`^GSPC`, `^STI`, or `^JKSE`) |

### 2.2 Market Telemetry & Live Intelligence (`/api/v1/market`)
Source: [`market.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/market.py)

| Method & Path | Purpose / Feature |
| :--- | :--- |
| `GET /api/v1/market/overview` | **`/markets` page**: Multi-asset overview table covering Equity Indices, Sector ETFs, FX pairs, Sovereign Yields, Commodities, and Unusual Moves |
| `GET /api/v1/market/summary` | Home Dashboard benchmark ribbon (`S&P 500`, `Nasdaq`, `Dow Jones`, `IHSG`, `STI`) and top movers |
| `GET /api/v1/market/status` | Navbar live Market Status Ribbon showing real-time open/lunch/closed session state for US (`EST`), SGX (`SGT`), and IDX (`WIB` Mon–Thu `09:00–12:00` / Fri `09:00–11:30` Session 1) |
| `GET /api/v1/market/fx` | Live FX cross-rates (`USD/SGD`, `USD/IDR`, `USD/JPY`, `SGD/IDR`, `SGD/JPY`, `EUR/USD`) used by global currency switcher and multi-currency converters |
| `GET /api/v1/market/convert?amount=&from_currency=&to_currency=` | Instant triangulated FX conversion used in Search Command Quick FX Conversion |
| `GET /api/v1/market/macro` | **`/macro` page**: US Treasury Yield Curve + MAS SORA + World Bank CPI + FX snapshot |
| `GET /api/v1/market/news?lens=` | **`/news` page**: Deduplicated RSS headlines filtered by lens (`ALL`, `US`, `ASIA`, `TECH`, `MACRO`, `MARKETS`) |
| `GET /api/v1/market/calendar` | **`/calendar` page**: Dynamic SGT Quarter Tracker + upcoming `yfinance` earnings & ex-dividend calendar |
| `GET /api/v1/market/models?base_currency=` | **`/models` page**: Live 10-Month SMA trend-following signals, portfolio concentration metrics, and first-order equity/FX stress tests |
| `GET /api/v1/market/health` | Data health telemetry (cache latency, stale feed detection) |
| `POST /api/v1/market/collect` | Manual cache-warming cycle for core market feeds. **Group admin only** (401/403 otherwise) |

### 2.3 Multi-Currency Portfolio Watcher (`/api/v1/portfolio`)
Source: [`portfolio.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/portfolio.py)

| Method & Path | Purpose / Feature |
| :--- | :--- |
| `GET /api/v1/portfolio/default` | Default sample multi-asset holdings list (`USD` base) |
| `GET /api/v1/portfolio/holdings` | Fetch workspace/user cloud-persisted holdings (auto-seeds defaults when empty) |
| `POST /api/v1/portfolio/holdings` | Create or update a portfolio holding lot on **`/portfolio`** |
| `PUT /api/v1/portfolio/holdings` | Replace full persisted portfolio holdings list |
| `DELETE /api/v1/portfolio/holdings/{holding_id}` | Remove a holding from persistent storage |
| `POST /api/v1/portfolio/holdings/reset` | Reset holdings back to the sample multi-asset watchlist portfolio |
| `GET /api/v1/portfolio/analyze?base_currency=` | Analyze default sample portfolio in `USD` (default), `SGD`, or `IDR` |
| `POST /api/v1/portfolio/analyze` | Analyze custom holdings: pure Stock vs. FX attribution (fees isolated), `>8%` cap / `>12%` trim concentration warnings, portfolio Beta/Vol, and sector/country/currency allocations |

### 2.4 Watchlist & Correlation Matrix (`/api/v1/watchlist`)
Source: [`watchlist.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/watchlist.py)

| Method & Path | Purpose / Feature |
| :--- | :--- |
| `GET /api/v1/watchlist/default` | Default 32-stock US + IDX + SGX universe |
| `GET /api/v1/watchlist` | Load user/workspace cloud watchlist |
| `POST /api/v1/watchlist/items` | Add ticker to cloud watchlist |
| `DELETE /api/v1/watchlist/items/{ticker}` | Remove ticker from cloud watchlist |
| `POST /api/v1/watchlist/sync` | Sync local watchlist changes across devices |
| `POST /api/v1/watchlist/validate` | Verify a ticker exists on Yahoo Finance before adding |
| `POST /api/v1/watchlist/correlation` | **`/watchlist` page**: Empirical and Marchenko-Pastur RMT denoised correlation matrix with automatic weekly (`W-FRI`) resampling across mixed market timezones |

### 2.5 Price Alerts, Securities, Streaming & Auth
| Router File | Endpoints | Purpose / Feature |
| :--- | :--- | :--- |
| [`alerts.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/alerts.py) | `GET/POST /api/v1/alerts`, `GET /triggered`, `DELETE /{alert_id}`, `POST /evaluate` | Persistent price threshold alerts (`ABOVE` / `BELOW`) evaluated against live quotes |
| [`securities.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/securities.py) | `GET/POST /api/v1/securities/master`, `GET /api/v1/securities/{ticker}` | Structured security master metadata (exchange, sector, asset type). `POST` is **Group admin only** |
| [`stream.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/stream.py) | `GET /api/v1/stream/quotes` (SSE), `WS /api/v1/stream/ws` | Real-time streaming snapshots, delta price ticks, FX cross-rates, and instant server-side alert push notifications |
| [`auth.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/auth.py) | `POST /api/v1/auth/register`, `POST /login`, `POST /admin/login`, `POST /logout`, `GET /me` | Optional cloud account authentication with automatic guest-workspace migration (`watchlist`, `portfolio`, `alerts`). `POST /logout` revokes the session on the server. Too many sign-in attempts answer 429 with `Retry-After` |
| [`main.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/main.py) | `GET /api/v1/health` | Service liveness check for Vercel, Cloud Run, and uptime monitors |
