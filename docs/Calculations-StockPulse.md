# StockPulse — Complete Mathematical & Quantitative Calculations Reference

This document provides the complete, implementation-accurate reference for every mathematical formula, quantitative model, trading rule, and financial calculation across the StockPulse backend (`backend/app/services/`) and frontend (`frontend/src/`).

---

## 1. Institutional Technical Desk & Quantitative Indicators

**Source:** [`backend/app/services/technical_desk.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/technical_desk.py)

### 1.1 Simple Moving Average (SMA), Slope & Realized Volatility
- **SMA:**
  $$\text{SMA}_n(t) = \frac{1}{n} \sum_{i=0}^{n-1} C_{t-i} \qquad (n \in \{20, 50, 200\})$$
- **Percentage Slope (lookback $L = 20$ bars):**
  $$\text{Slope}_{\%} = \text{round}\left(\frac{V_t - V_{t-L-1}}{V_{t-L-1}} \times 100,\ 2\right)$$
  Returns `0.0` if series length $\le L$ or $V_{t-L-1} = 0$.
- **Average True Range ($\text{ATR}_{14}$):** Wilder's exponential smoothing ($\alpha = 1/14$) of $\text{TR}_t = \max(H_t - L_t,\ |H_t - C_{t-1}|,\ |L_t - C_{t-1}|)$ (fallback `2%` of price if $< 2$ bars).
- **20-Day Realized Daily Volatility ($\sigma_{20\text{d}}$):** Sample standard deviation (`ddof=1`) of trailing 20 daily percentage returns (fallback `0.02`).

### 1.2 Wilder's Relative Strength Index ($\text{RSI}_{14}$)
Let $\Delta_t = C_t - C_{t-1}$, $G_t = \max(\Delta_t, 0)$, and $L_t = \max(-\Delta_t, 0)$.
- Seeded with simple mean of first $p = 14$ gains/losses, then smoothed recursively:
  $$\overline{G}_i = \frac{13\,\overline{G}_{i-1} + G_i}{14}, \qquad \overline{L}_i = \frac{13\,\overline{L}_{i-1} + L_i}{14}$$
- $\text{RSI} = 100 - \frac{100}{1 + \overline{G}/\overline{L}}$ (`50.0` if $< 15$ points, `100.0` if $\overline{L} = 0$).
- **Status:** `OVERBOUGHT` ($\ge 70$), `OVERSOLD` ($\le 30$), `NEUTRAL` ($30 < \text{RSI} < 70$).

### 1.3 MACD $(12, 26, 9)$
- $\text{MACD Line} = \text{EMA}_{12}(C) - \text{EMA}_{26}(C)$ (`adjust=False`)
- $\text{Signal Line} = \text{EMA}_{9}(\text{MACD Line})$
- $\text{Histogram} = \text{MACD Line} - \text{Signal Line}$ (`BULLISH` if $\ge 0$, else `BEARISH`).

### 1.4 Average Directional Index ($\text{ADX}_{14}$)
- Smooths $\text{TR}$, $+\text{DM}$, $-\text{DM}$ via Wilder smoothing ($\alpha = 1/14$), computes $+\text{DI}$, $-\text{DI}$, $\text{DX} = 100 \cdot \frac{|+\text{DI} - -\text{DI}|}{+\text{DI} + -\text{DI}}$, and $\text{ADX} = \text{EMA}_{\alpha}(\text{DX})$.
- **Trend Strength:** `STRONG_TREND` ($\ge 25$), `MODERATE_TREND` ($18 \le \text{ADX} < 25$), `WEAK_RANGE` ($< 18$).

### 1.5 Stochastic Oscillator ($\%K_{14}, \%D_3$)
$$\%K_t = 100 \cdot \frac{C_t - \min_{14}(L)}{\max_{14}(H) - \min_{14}(L)}, \qquad \%D_t = \text{SMA}_3(\%K)_t$$

### 1.6 Chaikin Money Flow ($\text{CMF}_{20}$)
$$\text{MFM}_t = \frac{(C_t - L_t) - (H_t - C_t)}{H_t - L_t}, \qquad \text{CMF}_{20} = \frac{\sum_{t=1}^{20} \text{MFM}_t \cdot V_t}{\sum_{t=1}^{20} V_t}$$
- **Status:** `NET_INFLOW` ($\ge 0.05$, displayed as positive volume flow), `NET_OUTFLOW` ($\le -0.05$, negative volume flow), `NEUTRAL`.

### 1.7 Causal Swing Pivots & Market Structure
- **Causal Pivot Confirmation (`window = 5`):** A pivot at bar $i$ is only confirmed once bar $i + 5$ has closed (`i in range(5, len(df) - 5)`), preventing lookahead bias in historical walk-forward evaluations.
- **Nearest Resistance:** Minimum swing high $> 1.005 \cdot C_{\text{now}}$ (fallback: 100-bar high or $1.05 \cdot C_{\text{now}}$).
- **Nearest Support:** Maximum swing low $< 0.995 \cdot C_{\text{now}}$ (fallback: 100-bar low or $0.95 \cdot C_{\text{now}}$).
- **300-Day Drawdown:** $\frac{C_{\text{now}} - \max_{300}(H)}{\max_{300}(H)} \times 100$.
- **Trend Structure:** `HH-HL`, `LH-LL`, or `NEUTRAL` from the last two confirmed swing highs and swing lows, with descriptions formatted directly from those pivot prices.

### 1.8 Volume Spread Analysis (VSA)
Over the last 20 bars:
- $\text{Up/Down Ratio} = \frac{\sum_{C_t \ge O_t} V_t}{\max(1,\ \sum_{C_t < O_t} V_t)}$ (`> 1.25`: Dominant Buying Volume; `< 0.80`: Dominant Selling Volume; else Balanced Volume).
- $\text{Volume Surge Ratio} = \frac{V_{\text{last}}}{\max(1,\ \overline{V}_{20})}$.
- **Selling Climax:** $\text{Surge} \ge 2.2$ AND $C < O$ AND $\text{Spread} > 1.3 \cdot \overline{\text{Spread}}_{20}$.
- **Stopping Volume:** $\text{Surge} \ge 1.7$ AND ($\text{Spread} < 0.85 \cdot \overline{\text{Spread}}_{20}$ OR $\text{Lower Shadow} > 0.5 \cdot \text{Spread}$).
- **Absorption:** $\text{Surge} \ge 1.6$ AND $C \ge O$.

### 1.9 Stan Weinstein 4-Stage Classification (with Uptrend Pullback & Stage 0 Unclear)
1. **Stage 4 (Markdown — `BEARISH`):** $C < \text{MA}_{200}$ AND ($\text{MA}_{200\text{ slope}} \le 0.2\%$ OR $C < \text{MA}_{50} < \text{MA}_{200}$). Confidence: `90%` (full bearish stack) or `75%`.
2. **Stage 2 (Advancing / Markup — `BULLISH`):** $C > \text{MA}_{200}$ AND $\text{MA}_{200\text{ slope}} \ge 0.2\%$ AND $C > \text{MA}_{50}$. Confidence: `90%` or `80%`.
3. **Stage 2 Uptrend Pullback (`BULLISH`):** $C > \text{MA}_{200}$ AND $\text{MA}_{200\text{ slope}} \ge 0.2\%$ AND $C \le \text{MA}_{50}$. Confidence: `70%`.
4. **Stage 1 (Accumulation / Base — `NEUTRAL`):** $|\text{MA}_{200\text{ slope}}| < 0.6\%$ AND $\frac{|C - \text{MA}_{200}|}{\text{MA}_{200}} < 0.08$ AND $\text{Drawdown}_{300\text{d}} < -20\%$. Confidence: `70%`.
5. **Stage 3 (Distribution / Top — `BEARISH`):** $\text{Drawdown}_{300\text{d}} > -15\%$ AND ($C < \text{MA}_{50}$ OR $\text{MA}_{200\text{ slope}} < 0.1\%$). Confidence: `75%`.
6. **Stage 0 (Unclear / Mixed Regime — `NEUTRAL`):** Fallback when none of Stages 1–4 cleanly match (`40%` confidence) -> returns **`NO SIGNAL`**, never a default buy.

### 1.10 ATR Stops, Volatility-Scaled Targets, Breakout Filters & 1%-Risk Position Sizing
- **Stage 0 (`NO SIGNAL`) & Stage 4 (`AVOID`):** All entry, stop, target, and sizing fields are `None` (`N/A`).
- **Stage 3 (`TAKE PROFIT`):** Trailing stop strictly below current price: $\text{SL} = \min(0.98 \cdot \text{MA}_{50},\ C_{\text{now}} - 1.5 \cdot \text{ATR}_{14})$ (fallback $0.96 \cdot C_{\text{now}}$ if $\ge C_{\text{now}}$). `target_1` only if $R > C_{\text{now}}$.
- **Stage 1:** `HOLD` unless $\text{CMF}_{20} \ge 0.05$.
- **Stage 2 Breakout Checks (`BUY ON BREAKOUT`):** When $C \ge 0.98 R$, requires **both** $\text{Excess Return vs Index} > 0\%$ AND $\text{Volume Surge} \ge 1.5\text{x}$. Otherwise downgrades to **`HOLD`**.
- **Stage 2 Pullback / Weakness (`BUY ON WEAKNESS`):** $\text{Buy Zone} = [S,\ (S + C)/2]$, $\text{Stop Loss} = \max(0.01,\ \text{Buy}_{\min} - 1.5 \cdot \text{ATR}_{14})$.
- **20-Day Volatility Envelope:** $\Delta_{20\text{d}} = C \cdot \text{clamp}(1.5 \cdot \sigma_{20\text{d}} \sqrt{20},\ 0.05,\ 0.30)$, bounding `target_1` and `target_2`.
- **1%-Risk Position Sizing (8% Weight Cap, Lot-Rounded):**
  $$\text{Shares} = \left\lfloor \frac{\min\left(\frac{0.01 \cdot \text{Equity}}{\text{Entry} - \text{SL}},\ \frac{0.08 \cdot \text{Equity}}{\text{Entry}}\right)}{\text{Lot Size}} \right\rfloor \times \text{Lot Size}$$
  where $\text{Lot Size} = 100$ for `.JK` and `.SI`, `1` otherwise.

### 1.11 5-Pillar Evidence Scores & Volatility-Scaled 20-Bar Scenarios
Uses **5 independent non-collinear pillars** (1 vote each: MA200 Trend, Swing Structure, Combined Volume Flow `CMF+VSA`, Combined Momentum `RSI+MACD`, and 20-bar Relative Strength) to compute an **Evidence Score** (`is_calibrated_probability = False`, bounds: `SIDEWAYS >= 10`, `UP >= 5`, `DOWN >= 5`, sum `= 100`).
- **20-Bar Scenario Targets:** $C \cdot (1 \pm \text{clamp}(1.25 \cdot \sigma_{20\text{d}} \sqrt{20},\ 0.03,\ 0.35))$.

### 1.12 Date-Aligned 1D Kalman Filter Beta
Normalizes both stock and benchmark series to timezone-naive calendar dates and inner-joins on shared trading days before running:
- State: $\beta_t = \beta_{t-1} + w_t$ ($Q = 10^{-4}$), Observation: $r_{\text{stock}, t} = \beta_t r_{\text{bench}, t} + v_t$ ($R = 10^{-3}$), $\hat{\beta}_0 = 1.0, P_0 = 1.0$.
- **Local Benchmarks (`1y` daily):** `^JKSE` (fallback `EIDO`) for `.JK`, `^STI` (fallback `ES3.SI`) for `.SI`, `^GSPC` for US/global.
- **Unexplained Variance:** $\text{clamp}\left(\frac{\text{Var}(e)}{\text{Var}(r_{\text{stock}})} \times 100,\ 0,\ 100\right)$.

### 1.13 RMT Correlation Matrix & Weekly Mixed-Market Alignment
- Detects mixed market timezones (`.JK`, `.SI`, `.T`, `.L`, US) and automatically resamples to **weekly Friday-aligned closes** (`W-FRI`) when `frequency="auto"` on mixed-timezone universes.
- Computes date-aligned empirical correlation $\mathbf{C}_{\text{raw}}$ (default UI view) and Marchenko-Pastur denoised $\mathbf{C}_{\text{clean}}$ with $\lambda_+ = (1 + \sqrt{N/T})^2$.

### 1.14 Walk-Forward Zero-Lookahead Backtester
**Function:** `run_technical_desk_backtest` (`GET /api/v1/stocks/{ticker}/backtest`)
- Starts after `warmup_bars = 200`; at each bar $i$ evaluates ONLY `df.iloc[:i+1]` with causal pivots, ATR stops, breakout volume + RS checks, and 1%-risk sizing (8% cap), executing entries/exits at bar $i+1$ `Open` (and intrabar stop-loss checks at `Low <= stop_loss`).
- Outputs Strategy vs. Index Total Return %, Excess Return %, CAGR %, Max Drawdown %, Sharpe Ratio, Win Rate %, Profit Factor, Trade Log, and Equity Curve.

---

## 2. Multi-Asset Portfolio Analytics & Track Record

**Source:** [`backend/app/services/portfolio_engine.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/portfolio_engine.py)

### 2.1 Pure Stock vs. FX Split (Trading Fees Isolated)
- $\text{Fees}_{\text{base}} = \text{Fees} \times \text{FX}_{\text{cost}}$
- $\text{Cost}_{\text{base}} = S \cdot P_{\text{cost}} \cdot \text{FX}_{\text{cost}} + \text{Fees}_{\text{base}}$
- $\text{Stock Move}_{\text{base}} = S \cdot (P_{\text{curr}} - P_{\text{cost}}) \cdot \text{FX}_{\text{cost}}$
- $\text{FX Move}_{\text{base}} = S \cdot P_{\text{curr}} \cdot (\text{FX}_{\text{curr}} - \text{FX}_{\text{cost}})$
- Exact identity: $\text{Unrealized P\&L}_{\text{base}} = \text{Stock Move}_{\text{base}} + \text{FX Move}_{\text{base}} - \text{Fees}_{\text{base}}$.

### 2.2 Dividend Withholding Taxes & US Estate Tax
- **US-Situs Equities:** `30%` US NRA withholding tax (`net = 0.70 * gross`), plus `$60,000` US Estate Tax exemption monitor.
- **Indonesian Equities (`.JK`):** Configurable `id_dividend_tax_rate` (default `20%` NRA WHT, configurable e.g. `10%` domestic PPh Final or `0%`).
- **Governance Caps:** `> 8%` concentration warning, `> 12%` trim warning.

### 2.3 Cashflow-Adjusted Track Record (Modified Dietz & TWRR)
- **Modified Dietz Return (%):**
  $$R_{\text{MD}} = \frac{V_{\text{end}} - V_{\text{start}} - \sum_i CF_i}{V_{\text{start}} + \sum_i w_i CF_i} \times 100, \qquad w_i = \frac{T - t_i}{T}$$
  where deposits are $+CF_i$ and withdrawals are $-CF_i$, and $V_{\text{end}}$ includes actual recorded net dividends from `/api/v1/portfolio/dividends`.
- **Time-Weighted Rate of Return (TWRR %):**
  $$\text{TWRR} = \left(\prod_{k} \frac{V_{\text{end}, k}}{V_{\text{begin}, k} + CF_k} - 1\right) \times 100$$

---

## 3. Indonesia Stock Exchange (IDX / BEI) Rules

**Source:** [`backend/app/services/idx_rules.py`](file:///c:/Users/User/Documents/Project/stockpulse/backend/app/services/idx_rules.py)

- **Tick Size (`Fraksi Harga`):** `< 200 -> Rp 1`, `200–499 -> Rp 2`, `500–1,999 -> Rp 5`, `2,000–4,999 -> Rp 10`, `>= 5,000 -> Rp 25`.
- **Auto Rejection Limits (`PRE_2027` vs. `POST_2027` effective `2027-01-01`):**
  - **Minimum Price Floor:** `Rp 1` (updated from Rp 50).
  - **ARA (Upper):** `<= 200 -> +35%`, `200–5,000 -> +25%`, `> 5,000 -> +20%`.
  - **ARB (Lower, `PRE_2027`):** `7%` across tiers (`POST_2027` switchable profile on `2027-01-01`).
- **Trading Hours (`Asia/Jakarta`, WIB UTC+7):**
  - **Mon–Thu:** Pre-Open `08:45–09:00`, Session 1 `09:00–12:00`, Lunch `12:00–13:30`, Session 2 `13:30–15:49`, Pre-Close `15:49–16:15`.
  - **Fri:** Session 1 `09:00–11:30`, Lunch `11:30–14:00`, Session 2 `14:00–15:49`.

---

## 4. Paper Trading, Estimated Price Impact & Charting VaR

**Sources:** [`usePaperTradingStore.ts`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/stores/usePaperTradingStore.ts), [`formatters.ts`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/lib/formatters.ts), [`PaperTradingDesk.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/PaperTradingDesk.tsx), [`IdxLotCalculator.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/IdxLotCalculator.tsx), [`PriceChart.tsx`](file:///c:/Users/User/Documents/Project/stockpulse/frontend/src/components/features/PriceChart.tsx)

- **Starting Balances:** `Rp 100,000,000` (IDR), `$10,000` (USD), `S$10,000` (SGD).
- **Market-Specific Broker Fees:**
  - **IDX (`.JK` / `IDR`):** `0.15%` Buy, `0.25%` Sell (rounded to integer Rp).
  - **SGX (`.SI` / `SGD`):** `0.08%` Buy/Sell (rounded to `0.01` SGD).
  - **US (`USD`):** `0.00%` (`$0.00` fee, 2-decimal precision).
- **Estimated Price Impact:** Requires real reported `volume > 0`; returns `N/A` / `Volume Unavailable` when missing (never fabricates ADV).
- **Charting & VaR:** SMA, EMA, Bollinger Bands $(20, 2)$, Cumulative VWAP, Historical VaR (95% / 99%), Parametric VaR (`1.645s` / `2.326s`), $\text{CVaR}_{95\%}$, and Annualized Volatility ($s\sqrt{252}$).
