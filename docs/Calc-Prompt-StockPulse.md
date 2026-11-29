# StockPulse — Master Calculation Implementation Prompt

Copy and paste the prompt below into an AI coding agent to implement, refactor, or audit the complete quantitative and financial calculation suite in **StockPulse** with exact numeric thresholds and zero-lookahead rules.

---

```markdown
You are a Senior Quantitative Software Engineer working on **StockPulse** (FastAPI + Pydantic backend, Next.js + TypeScript + Zustand frontend).

Implement and verify the complete mathematical and financial calculation suite across the backend and frontend according to the exact specifications and numeric thresholds below. Preserve strict type safety (`mypy` / `tsc --noEmit`) and write unit tests (`pytest` / `vitest`) for every formula and edge case.

---

### 1. Institutional Technical Desk Engine (`backend/app/services/technical_desk.py`)

1. **Moving Averages, Slope, ATR & Volatility**
   - `calculate_sma(series, period)` for `20`, `50`, `200`.
   - `calculate_slope(series, lookback=20)`: `round(((V_t - V_{t-21}) / V_{t-21}) * 100, 2)` (`0.0` if length `<= 20` or `V_{t-21} == 0`).
   - `calculate_atr(df, period=14)`: Wilder's smoothing (`alpha = 1/14`) of `TR = max(H-L, |H-C_prev|, |L-C_prev|)` (fallback `0.02 * close`).
   - `calculate_realized_daily_vol(series, window=20)`: sample std dev (`ddof=1`) of trailing 20 daily `%` returns (fallback `0.02`).

2. **Momentum & Flow Indicators**
   - `calculate_rsi(series, period=14)`: Wilder's smoothed RSI (`50.0` if `< 15` bars, `100.0` if `avg_loss == 0`). Status: `OVERBOUGHT >= 70`, `OVERSOLD <= 30`, else `NEUTRAL`.
   - `calculate_macd(series, fast=12, slow=26, signal=9)`: `EMA_12 - EMA_26`, `EMA_9(MACD)`, histogram `MACD - Signal` (`BULLISH` if `>= 0`, else `BEARISH`).
   - `calculate_adx(df, period=14)`: Wilder-smoothed `+DI`, `-DI`, `DX`, `ADX` (`STRONG_TREND >= 25`, `MODERATE_TREND 18–24.99`, `WEAK_RANGE < 18`).
   - `calculate_stochastic(df, k_period=14, d_period=3)`: `%K = 100 * (C - min14(L)) / (max14(H) - min14(L))`, `%D = SMA_3(%K)`.
   - `calculate_cmf(df, period=20)`: `sum(MFM * V) / sum(V)` where `MFM = ((C - L) - (H - C)) / (H - L)`. Status: `NET_INFLOW >= 0.05` (Positive Volume Flow), `NET_OUTFLOW <= -0.05` (Negative Volume Flow), else `NEUTRAL`.

3. **Causal Swing Pivots & Market Structure (`detect_swing_pivots`, `analyze_market_structure`)**
   - `detect_swing_pivots(df, window=5, causal=True)`: pivot at bar `i` is only emitted once bar `i + 5` has closed (`i in range(5, len(df) - 5)`), guaranteeing zero lookahead when passed `df.iloc[:t+1]`.
   - Nearest resistance: min swing high `> 1.005 * current_close` (fallback: 100-bar high or `1.05 * current_close`).
   - Nearest support: max swing low `< 0.995 * current_close` (fallback: 100-bar low or `0.95 * current_close`).
   - Trend structure (`HH-HL`, `LH-LL`, `NEUTRAL`) with description generated directly from actual pivot prices.

4. **Volume Spread Analysis (`analyze_vsa`)**
   - Over last 20 bars: `up_down_volume_ratio_20d = sum(V where C >= O) / max(1, sum(V where C < O))` (`> 1.25` Dominant Buying Volume, `< 0.80` Dominant Selling Volume, else Balanced Volume).
   - `volume_surge_ratio = V_last / max(1, mean(V_20))`.
   - `is_selling_climax`: `surge >= 2.2` and `C < O` and `spread > 1.3 * avg_spread_20`.
   - `is_stopping_volume`: `surge >= 1.7` and (`spread < 0.85 * avg_spread_20` or `lower_shadow > 0.5 * spread`).
   - `is_absorption`: `surge >= 1.6` and `C >= O`.

5. **Stan Weinstein 4-Stage Classification (`classify_weinstein_stage`)**
   - **Stage 4 (Markdown, `BEARISH`):** `C < MA200` and (`MA200_slope <= 0.2` or `C < MA50 < MA200`). Confidence `90` if `C < MA20 < MA50 < MA200`, else `75`.
   - **Stage 2 (Advancing, `BULLISH`):** `C > MA200` and `MA200_slope >= 0.2` and `C > MA50`. Confidence `90` if `C > MA20 > MA50 > MA200`, else `80`.
   - **Stage 2 Uptrend Pullback (`stage_number=2`, `BULLISH`):** `C > MA200` and `MA200_slope >= 0.2` and `C <= MA50`. Confidence `70`.
   - **Stage 1 (Accumulation/Base, `NEUTRAL`):** `abs(MA200_slope) < 0.6` and `abs(C - MA200) / MA200 < 0.08` and `drawdown_300d < -20.0`. Confidence `70`.
   - **Stage 3 (Distribution, `BEARISH`):** `drawdown_300d > -15.0` and (`C < MA50` or `MA200_slope < 0.1`). Confidence `75`.
   - **Stage 0 (Unclear/Mixed, `NEUTRAL`):** Fallback (`confidence = 40`). Never default unclear stocks to Stage 1 / Buy.
   - All stage descriptions and trade rationales must be dynamically generated from the actual computed numbers (never static text that contradicts `trend_structure`).

6. **ATR Trade Plan, Breakout Filters & 1%-Risk Position Sizing (`generate_trade_plan`)**
   - **Stage 0 (`NO SIGNAL`)** and **Stage 4 (`AVOID`)**: set `buy_area_min = buy_area_max = stop_loss = target_1 = target_2 = None`, `risk_reward_ratio = "N/A"`, and all sizing fields `None`.
   - **Stage 3 (`TAKE PROFIT`)**: trailing `stop_loss = min(0.98 * MA50, C - 1.5 * ATR_14)` strictly `< current_price` (fallback `0.96 * C` if needed); `target_1 = R` only if `R > C`, else `None`; `target_2 = None`.
   - **Stage 1**: `HOLD` unless `CMF_20 >= 0.05`.
   - **Stage 2 Breakout**: when `C >= 0.98 * R`, emit `BUY ON BREAKOUT` **only** if `alpha_pct > 0` AND `volume_surge_ratio >= 1.5`; otherwise emit `HOLD` with ATR trailing stop.
   - **Stage 2 Pullback/Weakness**: `BUY ON WEAKNESS` with `buy_min = S`, `buy_max = (S + C)/2`, `stop_loss = max(0.01, buy_min - 1.5 * ATR_14)`, and targets bounded by the 20-day volatility envelope `C * clamp(1.5 * vol_20d * sqrt(20), 0.05, 0.30)`.
   - **Position Sizing** (for `BUY ON BREAKOUT` / `BUY ON WEAKNESS`):
     `shares = floor(min((0.01 * equity) / (buy_max - stop_loss), (0.08 * equity) / buy_max) / lot_size) * lot_size` (`lot_size = 100` for `.JK`/`.SI`, `1` otherwise; default `equity = 100_000_000` for `.JK`, `10_000` otherwise).

7. **5-Pillar Evidence Scores & Volatility-Scaled Scenarios (`generate_scenarios`)**
   - Score **5 independent non-collinear pillars** (MA200 trend, Swing Structure, Combined Volume Flow `CMF+VSA`, Combined Momentum `RSI+MACD`, 20-bar Relative Strength).
   - Output `evidence_score` (and legacy alias `probability_pct`) with `is_calibrated_probability = False`, bounds `SIDEWAYS >= 10`, `UP >= 5`, `DOWN >= 5`, sum `= 100`.
   - Scale 20-bar targets by `C * (1 +/- clamp(1.25 * vol_20d * sqrt(20), 0.03, 0.35))`.

8. **Date-Aligned 1D Kalman Filter & Local Benchmarks (`calculate_kalman_beta`, `yahoo_finance.py`)**
   - Fetch `1y` daily benchmark history: `^JKSE` (fallback `EIDO`) for `.JK`, `^STI` (fallback `ES3.SI`) for `.SI`, `^GSPC` for US/global. Never score SGX/IDX against `^GSPC`.
   - Normalize stock and benchmark timestamps to tz-naive calendar dates and inner-join before running Kalman filter (`beta_0=1.0`, `P_0=1.0`, `Q=1e-4`, `R=1e-3`, drift threshold `+/- 0.15` over 10 bars).

9. **RMT Correlation Matrix (`calculate_watchlist_correlation`)**
   - When mixing market timezones (e.g. US + IDX/SGX) with `frequency="auto"`, resample aligned prices to weekly Friday closes (`W-FRI`) before computing returns.
   - Default frontend view to `Raw Empirical` and compute Marchenko-Pastur `lambda_plus = (1 + sqrt(N / T))^2` with constant shrinkage on noise eigenvalues.

10. **Walk-Forward Zero-Lookahead Backtester (`run_technical_desk_backtest`, `GET /api/v1/stocks/{ticker}/backtest`)**
    - Starting at `warmup_bars = 200`, slice `df.iloc[:i+1]` at each bar `i`, execute entries/exits at bar `i+1` `Open`, enforce intrabar `Low <= stop_loss`, apply market fees (`0.15%/0.25%` IDX, `0.08%` SGX, `0%` US), and report Strategy vs. Benchmark Total Return %, Excess Return %, CAGR %, Max Drawdown %, Sharpe Ratio, Win Rate %, Profit Factor, and Equity Curve.

---

### 2. Multi-Asset Portfolio & Track Record (`backend/app/services/portfolio_engine.py`, `db/store.py`, `api/v1/portfolio.py`)
- **Pure Stock vs. FX Split (fees isolated):**
  - `fees_base = fees * cost_fx_rate`
  - `stock_move_base = shares * (P_curr - P_cost) * cost_fx_rate`
  - `fx_move_base = shares * P_curr * (current_fx_rate - cost_fx_rate)`
  - Verify `unrealized_pnl_base == stock_move_base + fx_move_base - fees_base`.
- **Dividend Taxes & Estate Tax:** `30%` US WHT for US-situs + `$60,000` NRA estate tax alert; `20%` default (configurable) ID WHT for `.JK` holdings.
- **Track Record Cashflows & Dividends:** Persist deposits/withdrawals (`/portfolio/cashflows`) and actual paid dividends (`/portfolio/dividends`); compute **Modified Dietz** and **TWRR** returns.

---

### 3. IDX Rules (`backend/app/services/idx_rules.py`)
- **Tick Size:** `<200 -> 1`, `200–499 -> 2`, `500–1999 -> 5`, `2000–4999 -> 10`, `>=5000 -> 25`.
- **Current `PRE_2027` Regime (until `2026-12-31`):** `Rp 1` minimum price floor, ARA `35% / 25% / 20%`, ARB `7%` across all tiers.
- **Configurable `POST_2027` Switch (`>= 2027-01-01`):** `IDX_RULE_PROFILES["POST_2027"]` switchable by `effective_date` or `regime_override`.
- **Trading Hours (WIB):** Mon–Thu Session 1 `09:00–12:00`, Lunch `12:00–13:30`, Session 2 `13:30–15:49`; Fri Session 1 `09:00–11:30`, Lunch `11:30–14:00`, Session 2 `14:00–15:49`.

---

### 4. Paper Trading, Price Impact & Charting VaR (`frontend/src/`)
- **Accounts:** `Rp 100,000,000` (IDR), `$10,000` (USD), `S$10,000` (SGD).
- **Market Fees & Precision:** IDX `0.15%` buy / `0.25%` sell (integer Rp); SGX `0.08%` (`0.01` SGD precision); US `0%` (`0.01` USD precision).
- **Estimated Price Impact:** Never fabricate `15,000,000` ADV when `volume` is missing; display `N/A` / `Volume Unavailable`.
- **Charting & VaR:** SMA, EMA, Bollinger Bands `(20, 2)`, VWAP, Historical & Parametric VaR (95%/99%), `CVaR 95%`, and annualized volatility (`std * sqrt(252)`).
```
