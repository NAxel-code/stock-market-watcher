# StockPulse Calculator Review — Fix & Verification Report

**Date:** 2026-11-28  
**Scope:** Backend (`FastAPI` / `Pydantic` / `SQLite`) & Frontend (`Next.js` / `TypeScript` / `Zustand`)  
**Verification:** Backend `pytest` (`83 passed`), Frontend `tsc --noEmit` (`0 errors`), Frontend `vitest` (`25 files, 114 passed`)

---

## 1. Executive Summary

All 7 critical issues ("Entirely Wrong"), 10 quantitative/UX adjustments ("Slightly Wrong"), and the walk-forward backtesting requirement ("The Bigger Point") identified in the StockPulse Calculator Review have been resolved, tested, and documented.

---

## 2. Critical Fixes ("Entirely Wrong")

| # | Issue | Root Cause | Resolution | Files Modified |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **"I don't know" turns into "buy"** | Unmatched regimes fell back to Stage 1 (`BUY ON WEAKNESS`), and uptrend pullbacks (`C > MA200`, `C <= MA50`) had no rule. | Added explicit **Stage 2 - Uptrend Pullback**; changed unclear fallback to **Stage 0 (`NO SIGNAL`)** with no buy/stop/target levels. | [`technical_desk.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/technical_desk.py), [`schemas.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/models/schemas.py) |
| 2 | **SGX stocks measured against US market** | `^STI` history was fetched for `3mo` without fallback, and `calculate_kalman_beta` sliced arrays without aligning calendar dates. | Fetched `1y` local benchmark (`^STI` with `ES3.SI` fallback; `^JKSE` with `EIDO` fallback) and inner-joined stock/benchmark series on normalized calendar dates. | [`yahoo_finance.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/yahoo_finance.py), [`technical_desk.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/technical_desk.py) |
| 3 | **Explanation text contradicts numbers** | Static templated descriptions/rationales and generic filler lines (`Impending macro catalyst breakout`). | Generated all stage descriptions, rationales, and scenario drivers dynamically from actual computed pivots, MAs, RSI, CMF, and volume ratios. | [`technical_desk.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/technical_desk.py) |
| 4 | **Price levels that make no sense** | `AVOID` still populated stop/targets; `TAKE PROFIT` could place `ma50 * 0.98` above `current_price`. | Set `AVOID` and `NO SIGNAL` levels to `None` (`N/A`); constrained `TAKE PROFIT` trailing stop strictly `< current_price`. | [`technical_desk.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/technical_desk.py) |
| 5 | **Trading fees counted as currency losses** | `fx_contrib_base = unrealized_pnl - stock_alpha` absorbed `-fees_base`. | Isolated `fees_base = fees * cost_fx_rate` and computed `fx_contrib_base = shares * P_curr * (FX_curr - FX_cost)` so `PnL = Stock + FX - Fees`. | [`portfolio_engine.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/portfolio_engine.py) |
| 6 | **Indonesian market rules out of date** | Symmetrical 25% ARB, Rp 50 floor, and 11:30 Mon–Thu Session 1 close. | Updated `PRE_2027` regime to **7% ARB**, **Rp 1 floor**, and **12:00 WIB** Mon–Thu Session 1 (`11:30` Fri), with a configurable `POST_2027` switch on `2027-01-01`. | [`idx_rules.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/idx_rules.py) |
| 7 | **Track record pieces missing** | No cashflow-adjusted return, no actual dividend ledger, and no ID dividend tax. | Added **Modified Dietz** & **TWRR**, SQLite + REST endpoints for `/portfolio/cashflows` and `/portfolio/dividends`, and configurable ID WHT (`20%` default). | [`portfolio_engine.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/portfolio_engine.py), [`store.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/db/store.py), [`portfolio.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/portfolio.py) |

---

## 3. Quantitative & UX Adjustments ("Slightly Wrong")

1. **Evidence Score & Deduplicated Pillars:** Grouped collinear indicators into 5 independent pillars (`evidence_score`, `is_calibrated_probability = False`) and updated UI labels in [`AnalysisDeskTab.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/AnalysisDeskTab.tsx).
2. **Volatility-Scaled 20-Day Targets:** Bounded 20-bar scenario targets and trade targets using realized 20-day volatility ($\sigma_{20\text{d}}\sqrt{20}$).
3. **ATR-Based Stop Losses:** Replaced fixed 4–5% cushions with Wilder's `1.5 × ATR_14` stops in [`technical_desk.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/technical_desk.py).
4. **1%-Risk Position Sizing:** Added lot-rounded position sizing (`1%` account risk, capped at `8%` portfolio weight) in `TradePlan` and displayed it in [`AnalysisDeskTab.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/AnalysisDeskTab.tsx).
5. **Correlation Matrix Alignment:** Defaulted to `Raw Empirical` and auto-switched to weekly (`W-FRI`) returns when mixing market timezones in [`technical_desk.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/technical_desk.py) and [`DenoisedCorrelationHeatmap.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/DenoisedCorrelationHeatmap.tsx).
6. **Causal Turning-Point Finder:** `detect_swing_pivots(..., causal=True)` enforces `i + 5` bar confirmation for zero lookahead in historical evaluations.
7. **Weinstein Breakout Filters:** `BUY ON BREAKOUT` now requires both `alpha_pct > 0` and `volume_surge_ratio >= 1.5` (otherwise downgrades to `HOLD`).
8. **Honest Labels:** Renamed `Alpha` -> `Beat Index By`, `Brinson Attribution` -> `Stock vs. FX Split`, `Almgren-Chriss` -> `Estimated Price Impact`, and `Net Capital Outflow` -> `Pos./Neg. Volume Flow (CMF)` across [`AnalysisDeskTab.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/AnalysisDeskTab.tsx), [`page.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/app/portfolio/page.tsx), [`PaperTradingDesk.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/PaperTradingDesk.tsx), [`IdxLotCalculator.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/IdxLotCalculator.tsx), and [`i18n.ts`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/lib/i18n.ts).
9. **Paper Trading Fixes:** Added `S$10,000` SGD account, market-specific fees (`0%` US, `0.08%` SGX, `0.15%/0.25%` IDX), 2-decimal fee rounding for USD/SGD, and removed synthetic `15,000,000` ADV fabrication when volume is missing in [`usePaperTradingStore.ts`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/stores/usePaperTradingStore.ts) and [`formatters.ts`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/lib/formatters.ts).
10. **Exact-Number Reference & Prompt:** Updated [`Calculations-StockPulse.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/Calculations-StockPulse.md) and [`Calc-Prompt-StockPulse.md`](file:///c:/Users/User/Documents/Project/stockpulse/docs/Calc-Prompt-StockPulse.md) with all exact thresholds and formulas.

---

## 4. Walk-Forward Backtester ("The Bigger Point")

- Implemented `run_technical_desk_backtest` in [`technical_desk.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/technical_desk.py) and exposed `GET /api/v1/stocks/{ticker}/backtest` in [`stocks.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/api/v1/stocks.py).
- Evaluates strictly causal `df.iloc[:i+1]` slices after a 200-bar warmup, executes at `i+1` `Open`, enforces intrabar stop losses, applies market-specific fees, and compares Strategy vs. Local Index Return %, CAGR %, Max Drawdown %, Sharpe Ratio, Win Rate %, and Profit Factor.
- Integrated an interactive **Run 2Y Backtest** panel directly into [`AnalysisDeskTab.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/AnalysisDeskTab.tsx).

---

## 5. Verification Summary

- **Backend (`pytest -q`):** `83 passed`
- **Frontend Typecheck (`npx tsc --noEmit`):** Passed (`0 errors`)
- **Frontend Unit/Component Tests (`npm test -- --run`):** `25` test files passed (`114 passed`)
