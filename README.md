# 📈 StockPulse — Real-Time Equity & Quant Intelligence Terminal

<div align="center">

🌐 **Language / Bahasa:** **English** | [Bahasa Indonesia](./README.id.md)

</div>

> **StockPulse** is a real-time equity market watcher and quantitative intelligence suite covering United States (US), Singapore (SGX), and Indonesian (IDX / BEI) equities. Built with an Awwwards-inspired minimalist *Obsidian Vault* design system, serverless-ready architecture (*100% free tier*), TradingView-grade Lightweight Charts with a 1-click Technical Indicator Tray, Stan Weinstein 4-Stage Technical Desk analytics with 2-Year Walk-Forward Backtesting, multi-currency Stock vs. FX attribution, and zero-API-key live feeds across Macro, News, Earnings Calendar, Quant Models, and Global Market Heatmaps.

---

[![Frontend](https://img.shields.io/badge/Frontend-Next.js%2016%20(Turbopack)-black?logo=next.js)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![Styling](https://img.shields.io/badge/Design-Obsidian%20Vault%20Minimalist-07080A)](https://tailwindcss.com)
[![TypeScript](https://img.shields.io/badge/Language-TypeScript%205-3178C6?logo=typescript)](https://www.typescriptlang.org)
[![Charts](https://img.shields.io/badge/Charts-Lightweight--Charts%20v5-blue?logo=tradingview)](https://tradingview.github.io/lightweight-charts/)
[![Vitest](https://img.shields.io/badge/Vitest-100%20Passed%20(100%25)-green?logo=vitest)](https://vitest.dev)
[![Pytest](https://img.shields.io/badge/Pytest-86%20Passed%20(100%25)-green?logo=pytest)](https://pytest.org)
[![E2E Testing](https://img.shields.io/badge/Playwright-5%20Stages%20Passed-45ba4b?logo=playwright)](https://playwright.dev)
[![Database](https://img.shields.io/badge/Database-Supabase-3ECF8E?logo=supabase)](https://supabase.com)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel%20Production-success?logo=vercel&logoColor=white)](https://stock-market-watcher-lemon.vercel.app)
[![AI-Assisted](https://img.shields.io/badge/Development-AI--Assisted-8A2BE2)](#-ai-assisted-development)

---

## 📸 Latest Terminal UI Showcase & Live Captures

Below are fresh screenshot captures from the live StockPulse production deployment (`https://stock-market-watcher-lemon.vercel.app`):

### 1. 🖥️ Quant Terminal Dashboard & Stock Detail (TradingView Canvas)
| Terminal Dashboard (US, SGX & IDX) | Stock Detail & Technical Chart (`NVDA`) |
| :---: | :---: |
| ![Terminal Dashboard](./docs/screenshots/homepage-dark.png) | ![Stock Detail](./docs/screenshots/stock-detail.png) |

---

### 2. 💼 Multi-Currency Portfolio Watcher & Global Markets Intelligence
| Portfolio Watcher (`Stock vs. FX Split`) | Global Markets Intelligence Screen |
| :---: | :---: |
| ![Portfolio Tracker](./docs/screenshots/portfolio-live.png) | ![Markets Screen](./docs/screenshots/markets-live.png) |

---

## ⚡ Core Features

### 💼 1. Multi-Currency Portfolio Watcher (USD / SGD / IDR)
Clean read-and-track portfolio analytics across US, SGX, IDX, and LSE UCITS holdings:
- **Pure Stock vs. FX Attribution (Fees Isolated)**: Separates unrealized P&L strictly between local stock price movement, currency translation, and isolated transaction fees (`Unrealized P&L = Stock Move + FX Move - Fees`).
- **Concentration Governance**: Automatic single-position alerts at **>8% cap** and **>12% trim**, plus portfolio Beta and annualized volatility metrics.
- **Asset Allocation Breakdowns**: Interactive breakdown views by **Sector**, **Country**, and **Currency** (`USD` native default, or `SGD` / `IDR`).
- **Cloud & Local Persistence**: Workspace-scoped cloud sync with automatic local storage fallback.

---

### 🕯️ 2. Professional Financial Charting & Quick Indicator Tray
Powered by TradingView's high-performance HTML5 canvas engine (`lightweight-charts` v5.2) with sub-millisecond redraws:
- **Chart Presentation Modes**:
  - **Candlestick (`Candle`)**: Crisp wicks and bodies in Neo-Emerald (`#00E599`) and Crimson (`#FF3B56`).
  - **OHLC Bar (`Bar`)**: Classic Wall Street bar representation with left open and right close ticks.
  - **Value at Risk Distribution (`VaR Risk`)**: Quantitative risk distribution calculating **1-Day 95% VaR**, **1-Day 99% Tail Risk**, **Conditional VaR (CVaR 95%)**, **Annualized Volatility**, and daily return histograms.
  - **Area Trend (`Area`)**: Smooth price curves with adaptive linear gradient fills.
- **Institutional Technical Indicator Tray**: 1-click toggle bar with colored signal dots directly above the chart:
  - **EMA 9** (Cyan `#00B2FF`): Short-term momentum trigger.
  - **EMA 21** (Neo-Emerald `#00E599`): Swing trend baseline.
  - **SMA 20** (Royal Blue `#3B82F6`): Mean reversion indicator.
  - **EMA 50** (Amber `#FFB800`): Medium-term institutional trendline.
  - **EMA 200** (Purple `#A855F7`): Macro bull/bear boundary.
  - **Bollinger Bands (20, 2)**: Upper band, 20 SMA middle line, and lower band.
  - **VWAP (Volume-Weighted Average Price)** (Gold `#FACC15`): Cumulative intraday volume-weighted benchmark.
  - **Volume Histogram**: Synchronized volume overlay with directional color-coding.
- **Visual Trading Price Lines**: Projects horizontal dashed lines directly onto the chart canvas when simulated positions are open (`SIM ENTRY`, `SIM TP`, `SIM SL`).
- **Expanded Theater Canvas Mode**: 1-click button to expand chart canvas height from 340px to 520px for high-density technical analysis.

---

### 🏛️ 3. Institutional Technical Analysis Desk (PRO Tab)
Algorithmic technical intelligence engine built on classical quantitative trading principles:
- **Stan Weinstein 4-Stage Analysis + Uptrend Pullback & Stage 0**: Classifies market phases into **Stage 1 (Base)**, **Stage 2 (Markup / Uptrend Pullback)**, **Stage 3 (Distribution)**, **Stage 4 (Markdown)**, or **Stage 0 (Unclear -> `NO SIGNAL`)** with data-driven descriptions.
- **Causal Swing Pivots & Market Structure**: Zero-lookahead `i + 5` confirmed swing highs/lows (`HH-HL` / `LH-LL`), dynamic support & resistance, 300-day peak drawdown, and 20/50/200-day Moving Average alignment.
- **Volume Spread Analysis (VSA) & Momentum**: 20-day up/down volume ratio, volume surge multipliers, selling climaxes, stopping volume, absorption, RSI (14), MACD (12, 26, 9), ADX (14), Stochastic, and CMF (20).
- **5-Pillar Evidence Scores & Volatility-Scaled Scenarios**: Uncalibrated multi-pillar evidence scores and 20-bar price targets scaled by realized 20-day volatility ($\sigma_{20\text{d}}\sqrt{20}$).
- **ATR Trade Levels & Walk-Forward Backtest**: Produces verdicts (**Buy on Breakout** requiring volume surge $\ge 1.5\text{x}$ and positive relative strength, **Buy on Weakness**, **Take Profit**, **Hold**, **Avoid**, **No Signal**) with `1.5× ATR` stop levels and a **2-Year Walk-Forward Backtester** (`/api/v1/stocks/{ticker}/backtest`).

---

### 🇮🇩 4. Indonesian Stock Exchange (IDX / BEI) Mechanics
- **Auto Rejection Limits (`PRE_2027` & `POST_2027`)**: Official ARA (`+35% / +25% / +20%`) and ARB (`7%` symmetric pre-2027 rule profile, configurable for `2027-01-01`), minimum Rp 1 price floor, and accurate Mon–Thu (`09:00–12:00` Session 1) / Fri WIB trading hours.
- **Standardized Ticker Format**: Seamless `.JK` suffix support across all IDX counters (e.g., `BBCA.JK`, `BBRI.JK`, `TLKM.JK`, `GOTO.JK`).
- **Live WIB Ticking Clock**: Real-time Jakarta market clock updating every second without requiring page reloads.

---

### 🔬 5. Quantitative Finance & Live Intelligence Feeds (`/macro`, `/news`, `/calendar`, `/models`, `/map`)
- **Live Macro Telemetry (`/macro`)**: Real-time US Treasury Par Yield Curve (`home.treasury.gov` CSV + Yahoo fallback), `10Y − 2Y` yield spread, MAS SORA (`eservices.mas.gov.sg`), World Bank CPI inflation, and live FX rates.
- **Live Market News (`/news`)**: Aggregated Yahoo Finance, CNBC Markets, and Google News Asia RSS feeds with region/topic filters.
- **Live Earnings & Dividend Calendar (`/calendar`)**: Dynamic SGT quarter/session countdown paired with live `yfinance` upcoming earnings & ex-dividend events.
- **10-Month SMA Quant Models (`/models`)**: Live 210-day SMA trend-following signals across core ETFs (`CSPX.L`, `VWRA.L`, `QQQ`, `ES3.SI`, `GC=F`) and dynamic portfolio concentration + stress scenarios.
- **Interactive Global Heatmap (`/map`)**: Live batch-quote treemap covering US (16 names), IDX (8 `.JK` names), and SGX (6 `.SI` names) with `1D` vs. `From High` toggles.
- **Date-Aligned Kalman Filter Beta & RMT Correlation Heatmap**: Computes time-varying systematic beta ($\beta_t$) against local benchmarks (`^GSPC`, `^STI`, `^JKSE`) and offers Weekly Friday-aligned correlation matrices with Marchenko-Pastur denoising.

---

### 🌟 6. Minimalist Obsidian Vault Design System & Onboarding
- **Awwwards-Caliber Aesthetic**: Deep Obsidian Void (`#07080A`), Monolith containers (`#0D0F14`), architectural hairline frames (`#161C26`), Neo-Emerald (`#00E599`), and Crimson Laser (`#FF3B56`).
- **Brand Identity**: Custom vector geometric *Dynamic Aperture Vector* logo mark and multi-resolution SVG browser tab favicon (`favicon.svg` & `icon.svg`).
- **5-Step Live Element Spotlight Tour**: Dynamically targets active DOM elements with smooth scrolling and true cutout masks:
  1. `tour-market-status`: Trading hours for IDX (09:00 - 16:00 WIB) & US Wall Street (21:30 - 04:00 WIB).
  2. `tour-search-command`: Global shortcut <kbd>Cmd+K</kbd> / <kbd>Ctrl+K</kbd> and `.JK` suffix conventions.
  3. `tour-market-summary`: 4 benchmark indices (S&P 500, Nasdaq, Dow Jones, IHSG) with mini sparklines.
  4. `tour-sector-filter`: Instant filters for exchange (**All**, **US**, **IDX**) and sector categories.
  5. `tour-stock-grid`: Real-time stock cards, charts, and price alerts.

---

## 🛠️ Tech Stack

| Layer | Technology | Description |
|---|---|---|
| **Frontend Framework** | **Next.js 16.3.8 (App Router)** | Fullstack React framework with ultra-fast Turbopack bundler |
| **UI Library** | **React 19** & **Tailwind CSS v4** | Modern component styling with minimalist Obsidian Vault theme tokens |
| **Chart Engines** | **TradingView Lightweight Charts v5.2** & **Recharts v3** | Canvas Candlestick, OHLC Bar, Area, Indicator Tray, and VaR return distribution |
| **Live Feeds** | **US Treasury, MAS SORA, World Bank, RSS, yfinance** | Zero-API-key live macro yields, CPI, news feeds, and upcoming earnings/dividends |
| **Primitives & Icons** | **Radix UI**, **CMDK**, **Lucide React** | Accessible dialogs, popovers, keyboard-first command palette, and vector icons |
| **State Management** | **TanStack Query v5** & **Zustand v5** | Server-state caching and centralized client store with `localStorage` persistence |
| **Backend API** | **FastAPI (Python 3.12)** | Asynchronous Python REST API with Pydantic v2 validation and technical desk math |
| **Data Provider** | **yfinance (Yahoo Finance)** + **cachetools** | Zero-cost market data provider with in-memory TTL caching |
| **Database & Auth** | **SQLite** (`backend/app/db/store.py`) | Users, watchlists, portfolios and alerts. On Vercel the file sits in an instance's ephemeral `/tmp`, so production storage is best-effort until the storage decision lands (see `docs/Deployment-StockPulse.md`); the Supabase settings are not wired in |
| **Testing** | **Vitest** (100 tests), **Pytest** (86 tests) | 100% test pass rate across unit and service suites (186 tests total) |
| **Deployment** | [**Vercel Serverless**](https://stock-market-watcher-lemon.vercel.app) | Frontend and FastAPI backend are both Vercel services (`vercel.json`); Vercel deploys every PR as a preview and `master` as production. `backend/Dockerfile` and `docker-compose.yml` are for local runs only |

---

## 🚀 Quick Start Guide

### Prerequisites
- **Node.js** v20+ and npm
- **Python** 3.12+

---

### 1. Clone the Repository
```bash
git clone https://github.com/NAxel-code/stock-market-watcher.git
cd stock-market-watcher
```

---

### 2. Start Backend (FastAPI)
```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
.\venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy environment variables
cp .env.example .env

# Run development server
uvicorn app.main:app --reload --port 8000
```
- Backend API running at: `http://localhost:8000`
- Interactive Swagger / OpenAPI docs: `http://localhost:8000/docs`

---

### 3. Start Frontend (Next.js 16)
Open a new terminal tab at the project root:
```bash
cd frontend

# Install dependencies
npm install

# Copy environment variables
cp .env.example .env.local

# Run development server
npm run dev
```
- Open browser at: `http://localhost:3000`

---

## 🧪 Automated Testing

This project follows rigorous *Test-Driven Development (TDD)* to guarantee stability across components, chart series, trading simulator math, and financial calculators.

### Frontend Unit & Component Tests (Vitest)
```bash
cd frontend
npm test -- --run
```
> **Latest Test Run**: **100 / 100 tests passed (100% PASS)** across 23 test files (`IdxLotCalculator.test.tsx`, `DenoisedCorrelationHeatmap.test.tsx`, `TutorialModal.test.tsx`, `SpotlightTour.test.tsx`, `MarketsPage.test.tsx`, `PortfolioPage.test.tsx`, `PriceChart.test.tsx`, `AnalysisDeskTab.test.tsx`, `StockCard.test.tsx`, `formatters.test.ts`, `api.test.ts`, `indicators.test.ts`, etc.).

### Backend Unit & Service Tests (Pytest)
```bash
cd backend
.\venv\Scripts\python.exe -m pytest -q
```
> **Latest Test Run**: **86 / 86 tests passed (100% PASS)** across 13 test suites (`test_technical_desk.py`, `test_portfolio.py`, `test_intelligence.py`, `test_idx_rules.py`, `test_api.py`, `test_yahoo_finance_service.py`, `test_streaming_and_persistence.py`, `test_schemas.py`, `test_securities.py`, `test_alerts.py`, `test_markets_screen.py`, `test_data_collector.py`, `test_coingecko_features.py`).
>
> 📚 Full External & Internal API Reference: [docs/API-Reference-StockPulse.md](./docs/API-Reference-StockPulse.md).

### End-to-End Browser Automation (Playwright)
```bash
python scripts/test_webapp_playwright.py
```
> **Latest Test Run**: **5 / 5 stages passed**:
> 1. Home Dashboard initial load and WIB clock telemetry.
> 2. Stock Detail page navigation (`/stocks/BBCA.JK`).
> 3. Technical Indicator Tray activation (EMA 9, EMA 21, BB, VWAP).
> 4. Paper Trading order execution and balance deduction.
> 5. Canvas horizontal trading price lines verification (`SIM ENTRY`, `SIM TP`, `SIM SL`).

---

## 📁 Monorepo Structure

```
stock-market-watcher/
├── package.json               # Root monorepo npm workspaces
├── vercel.json                # Vercel deployment & serverless proxy routing
├── docs/                      # PRD, architectural diagrams, visual assets
│   └── screenshots/           # UI, chart indicators, and paper trading captures
├── frontend/                  # Next.js 16 App Router
│   ├── public/
│   │   ├── favicon.svg        # Vector Dynamic Aperture browser favicon
│   │   └── icon.svg           # High-resolution vector PWA app icon
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx     # Root layout with dark mode & query client
│   │   │   ├── page.tsx       # Main dashboard page
│   │   │   ├── macro/         # Live Treasury yield curve, MAS SORA, World Bank CPI & FX
│   │   │   ├── news/          # Live Yahoo / CNBC / Google News RSS feed
│   │   │   ├── calendar/      # Dynamic SGT tracker + live yfinance earnings & ex-dividends
│   │   │   ├── models/        # Live 10-Month SMA trend signals & stress tests
│   │   │   ├── map/           # Live US / IDX / SGX batch treemap heatmap
│   │   │   ├── portfolio/     # Multi-currency portfolio watcher & Stock vs. FX attribution
│   │   │   ├── stocks/[ticker]# Dynamic stock detail & analytics page
│   │   │   └── watchlist/     # Dedicated watchlist manager page
│   │   ├── components/
│   │   │   ├── features/      # PriceChart, AnalysisDeskTab, IdxLotCalculator, etc.
│   │   │   ├── layout/        # Navbar, MarketStatusRibbon, ThemeToggle
│   │   │   └── ui/            # StockPulseLogo, Button, Dialog, Badge, Skeleton
│   │   ├── hooks/             # TanStack Query custom hooks
│   │   ├── lib/               # indicators, formatters, api client, utilities
│   │   ├── stores/            # useUIStore
│   │   └── types/             # TypeScript interfaces (StockQuote, Returns, StageInfo, etc.)
│   └── next.config.ts         # Turbopack configuration & API proxy rewrites
└── backend/                   # FastAPI Python backend
    ├── pyproject.toml         # PEP 621 packaging standard (uv/hatchling)
    ├── app/
    │   ├── api/v1/            # Endpoints: stocks, market, portfolio, watchlist, alerts, auth
    │   ├── core/              # App config, exceptions, structured logging
    │   ├── models/            # Pydantic schemas (StockQuote, AnalysisDeskResponse, etc.)
    │   ├── services/          # yfinance, intelligence, technical desk, portfolio engine, idx_rules
    │   └── db/                # SQLite / Supabase persistence store
    └── tests/                 # Pytest test suite (86 tests)
```

---

## 📌 Issue Tracking & Fix History (GitHub Issues)

All architectural enhancements and bug fixes are comprehensively documented in the repository's GitHub Issue Tracker:

| Issue | Title & Scope | Labels | Resolution Commit |
| :---: | :--- | :--- | :--- |
| [**#1**](https://github.com/NAxel-code/stock-market-watcher/issues/1) | `feat(tutorial): Interactive Spotlight Tour with live DOM element highlighting` | `enhancement`, `accessibility` | [`9dd1236`](https://github.com/NAxel-code/stock-market-watcher/commit/9dd1236) |
| [**#2**](https://github.com/NAxel-code/stock-market-watcher/issues/2) | `feat(tutorial): Interactive feature guide and ticker cheat sheet modal` | `enhancement`, `documentation` | [`67936c5`](https://github.com/NAxel-code/stock-market-watcher/commit/67936c5) |
| [**#3**](https://github.com/NAxel-code/stock-market-watcher/issues/3) | `fix(currency): Market indices formatted as currency and USD/IDR inconsistency across views` | `bug` | [`628c04a`](https://github.com/NAxel-code/stock-market-watcher/commit/628c04a) |
| [**#4**](https://github.com/NAxel-code/stock-market-watcher/issues/4) | `refactor(ui): UI/UX audit for financial terminal aesthetic and contrast compliance` | `enhancement` | [`666d010`](https://github.com/NAxel-code/stock-market-watcher/commit/666d010) |
| [**#5**](https://github.com/NAxel-code/stock-market-watcher/issues/5) | `feat(watchlist): Sector and market filter explorer for US & IDX bluechip tickers` | `enhancement` | [`7c9e456`](https://github.com/NAxel-code/stock-market-watcher/commit/7c9e456) |
| [**#6**](https://github.com/NAxel-code/stock-market-watcher/issues/6) | `feat(analytics): 7-day sparklines, multi-horizon returns, and 52-week peak distance` | `enhancement` | [`cb16a4a`](https://github.com/NAxel-code/stock-market-watcher/commit/cb16a4a) |
| [**#7**](https://github.com/NAxel-code/stock-market-watcher/issues/7) | `fix(deploy): Vercel monorepo configuration, python uv packaging, and serverless routing` | `bug` | [`26788c2`](https://github.com/NAxel-code/stock-market-watcher/commit/26788c2) |
| [**#8**](https://github.com/NAxel-code/stock-market-watcher/issues/8) | `fix(nextjs16): Next.js 16 dynamic route params Promise and CommandDialog context wrap` | `bug` | [`36b919d`](https://github.com/NAxel-code/stock-market-watcher/commit/36b919d) |
| [**#9**](https://github.com/NAxel-code/stock-market-watcher/issues/9) | `feat(ui): Complete UI/UX redesign to Awwwards standards with minimalist Obsidian Vault theme, new vector logo & tab favicon` | `enhancement` | [`41ca752`](https://github.com/NAxel-code/stock-market-watcher/commit/41ca752) |
| [**#10**](https://github.com/NAxel-code/stock-market-watcher/issues/10) | `feat(trading): Paper Trading Simulator desk, institutional Indicator Tray, and IDX fraksi harga snapping` | `enhancement` | [`59bd86a`](https://github.com/NAxel-code/stock-market-watcher/commit/59bd86a) & [`42bc6e9`](https://github.com/NAxel-code/stock-market-watcher/commit/42bc6e9) |

---

## 🤖 AI-Assisted Development

This project was engineered using *AI-assisted pair programming* (Google DeepMind Antigravity) for system architecture, component design, and test-driven verification (*Test-Driven Development*), guided by human software engineering principles focusing on clean code, zero speculative abstractions, and financial domain precision.

---

## 📄 License

Distributed under the **MIT** License. See [LICENSE](./LICENSE) for full terms.
