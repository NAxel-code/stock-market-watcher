"""Institutional Technical Desk Analytical Engine.

Implements Stan Weinstein 4-Stage Analysis, Market Structure (HH-HL / LH-LL),
Volume Spread Analysis (VSA), Chaikin Money Flow (CMF), Momentum Indicators,
Volatility-Scaled 3-Scenario Projections, ATR-Sized Actionable Trade Plans,
1D Kalman Filter Market Sensitivity, RMT Correlation Matrix, and Walk-Forward Backtesting.
"""

from datetime import datetime, timezone
import logging
import math

from cachetools import TTLCache
import numpy as np
import pandas as pd

from app.models.schemas import (
    AnalysisDeskResponse,
    BacktestResponse,
    BacktestTradeRecord,
    MarketStructure,
    MomentumMetrics,
    RelativeStrengthMetrics,
    ScenarioProjection,
    StageInfo,
    TradePlan,
    VsaMetrics,
    WatchlistCorrelationResponse,
)

logger = logging.getLogger(__name__)

# In-memory cache for technical desk reports (5-minute TTL)
_desk_cache: TTLCache[str, AnalysisDeskResponse] = TTLCache(maxsize=100, ttl=300)


def _normalize_date_index(series: pd.Series) -> pd.Series:
    """Normalize a pandas Series index to tz-naive calendar dates for cross-market alignment."""
    s = series.copy()
    idx = pd.to_datetime(s.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    s.index = idx.normalize()
    s = s[~s.index.duplicated(keep="last")]
    return s.sort_index()


def calculate_sma(series: pd.Series, period: int) -> pd.Series:
    """Calculate Simple Moving Average."""
    return series.rolling(window=period).mean()


def calculate_slope(series: pd.Series, lookback: int = 20) -> float:
    """Calculate percentage slope of a series over lookback bars."""
    clean = series.dropna()
    if len(clean) <= lookback:
        return 0.0
    current_val = float(clean.iloc[-1])
    prev_val = float(clean.iloc[-lookback - 1])
    if prev_val == 0.0:
        return 0.0
    return round(((current_val - prev_val) / prev_val) * 100, 2)


def calculate_atr(df: pd.DataFrame, period: int = 14) -> float:
    """Calculate Wilder's Average True Range (ATR)."""
    if len(df) < 2:
        return round(float(df["Close"].iloc[-1]) * 0.02, 4) if len(df) == 1 else 0.0

    high = df["High"].astype(float)
    low = df["Low"].astype(float)
    close = df["Close"].astype(float)
    prev_close = close.shift(1)

    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    eff_period = min(period, max(1, len(df) - 1))
    atr_series = tr.ewm(alpha=1.0 / eff_period, adjust=False).mean()
    atr_val = float(atr_series.iloc[-1])
    if math.isnan(atr_val) or atr_val <= 0:
        return round(float(close.iloc[-1]) * 0.02, 4)
    return round(atr_val, 4)


def calculate_realized_daily_vol(series: pd.Series, window: int = 20) -> float:
    """Calculate realized daily return standard deviation (as decimal, e.g. 0.02)."""
    clean = series.dropna().astype(float)
    if len(clean) < 5:
        return 0.02
    rets = clean.pct_change().dropna().tail(window)
    if len(rets) < 3:
        return 0.02
    vol = float(rets.std(ddof=1))
    if math.isnan(vol) or vol <= 0:
        return 0.015
    return vol


def calculate_cmf(df: pd.DataFrame, period: int = 20) -> float:
    """Calculate Chaikin Money Flow (CMF) over specified period."""
    if len(df) < period:
        period = max(1, len(df))

    recent = df.tail(period)
    high = recent["High"].astype(float)
    low = recent["Low"].astype(float)
    close = recent["Close"].astype(float)
    volume = recent["Volume"].astype(float)

    high_low_diff = high - low
    mfm = np.where(
        high_low_diff > 0,
        ((close - low) - (high - close)) / high_low_diff,
        0.0,
    )
    mfv = mfm * volume
    total_volume = volume.sum()
    if total_volume <= 0:
        return 0.0
    return round(float(mfv.sum() / total_volume), 4)


def calculate_rsi(series: pd.Series, period: int = 14) -> float:
    """Calculate Wilder's Relative Strength Index (RSI)."""
    clean = series.dropna()
    if len(clean) < period + 1:
        return 50.0

    delta = clean.diff().dropna()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.iloc[:period].mean()
    avg_loss = loss.iloc[:period].mean()

    for i in range(period, len(delta)):
        avg_gain = (avg_gain * (period - 1) + gain.iloc[i]) / period
        avg_loss = (avg_loss * (period - 1) + loss.iloc[i]) / period

    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return round(float(rsi), 2)


def calculate_macd(
    series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[float, float, float]:
    """Calculate MACD line, signal line, and histogram."""
    clean = series.dropna()
    if len(clean) < slow + signal:
        return 0.0, 0.0, 0.0

    fast_ema = clean.ewm(span=fast, adjust=False).mean()
    slow_ema = clean.ewm(span=slow, adjust=False).mean()
    macd_line = fast_ema - slow_ema
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    hist = macd_line - signal_line

    return (
        round(float(macd_line.iloc[-1]), 4),
        round(float(signal_line.iloc[-1]), 4),
        round(float(hist.iloc[-1]), 4),
    )


def calculate_adx(df: pd.DataFrame, period: int = 14) -> float:
    """Calculate Average Directional Index (ADX)."""
    if len(df) < period * 2:
        return 20.0

    high = df["High"].astype(float)
    low = df["Low"].astype(float)
    close = df["Close"].astype(float)
    prev_close = close.shift(1)

    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    up_move = high - high.shift(1)
    down_move = low.shift(1) - low

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    tr_smooth = pd.Series(tr).ewm(alpha=1 / period, adjust=False).mean()
    plus_di = 100 * (pd.Series(plus_dm, index=df.index).ewm(alpha=1 / period, adjust=False).mean() / tr_smooth)
    minus_di = 100 * (pd.Series(minus_dm, index=df.index).ewm(alpha=1 / period, adjust=False).mean() / tr_smooth)

    di_sum = plus_di + minus_di
    dx = np.where(di_sum > 0, 100 * (plus_di - minus_di).abs() / di_sum, 0.0)
    adx = pd.Series(dx, index=df.index).ewm(alpha=1 / period, adjust=False).mean()

    return round(float(adx.iloc[-1]), 2)


def calculate_stochastic(
    df: pd.DataFrame, k_period: int = 14, d_period: int = 3
) -> tuple[float, float]:
    """Calculate Stochastic %K and %D."""
    if len(df) < k_period + d_period:
        return 50.0, 50.0

    low_min = df["Low"].rolling(window=k_period).min()
    high_max = df["High"].rolling(window=k_period).max()
    denom = high_max - low_min

    fast_k = np.where(denom > 0, 100 * (df["Close"] - low_min) / denom, 50.0)
    k_series = pd.Series(fast_k, index=df.index)
    d_series = k_series.rolling(window=d_period).mean()

    return round(float(k_series.iloc[-1]), 2), round(float(d_series.iloc[-1]), 2)


def detect_swing_pivots(
    df: pd.DataFrame, window: int = 5, causal: bool = True
) -> tuple[list[float], list[float]]:
    """Detect local swing highs and swing lows.

    When `causal=True` (default), a pivot at bar `i` is only emitted once
    all `window` confirmation bars after `i` have closed (`i + window < len(df)`),
    preventing lookahead bias in historical walk-forward evaluations.
    """
    highs = df["High"].values
    lows = df["Low"].values
    n = len(df)

    swing_highs: list[float] = []
    swing_lows: list[float] = []

    end_idx = n - window
    for i in range(window, max(window, end_idx)):
        current_high = highs[i]
        current_low = lows[i]

        is_pivot_high = all(current_high >= highs[i - j] for j in range(1, window + 1)) and all(
            current_high >= highs[i + j] for j in range(1, window + 1)
        )
        is_pivot_low = all(current_low <= lows[i - j] for j in range(1, window + 1)) and all(
            current_low <= lows[i + j] for j in range(1, window + 1)
        )

        if is_pivot_high:
            swing_highs.append(float(current_high))
        if is_pivot_low:
            swing_lows.append(float(current_low))

    if not swing_highs:
        swing_highs = [float(df["High"].max())]
    if not swing_lows:
        swing_lows = [float(df["Low"].min())]

    return swing_highs, swing_lows


def analyze_market_structure(df: pd.DataFrame) -> MarketStructure:
    """Analyze price swings, support/resistance pivots, and MA alignment."""
    current_close = float(df["Close"].iloc[-1])
    swing_highs, swing_lows = detect_swing_pivots(df, window=5, causal=True)

    # Resistances strictly above current price
    resistances_above = [sh for sh in swing_highs if sh > current_close * 1.005]
    nearest_resistance = min(resistances_above) if resistances_above else float(df["High"].tail(100).max())
    if nearest_resistance <= current_close:
        nearest_resistance = round(current_close * 1.05, 2)

    # Supports strictly below current price
    supports_below = [sl for sl in swing_lows if sl < current_close * 0.995]
    nearest_support = max(supports_below) if supports_below else float(df["Low"].tail(100).min())
    if nearest_support >= current_close or nearest_support <= 0:
        nearest_support = round(current_close * 0.95, 2)

    # 300-day peak drawdown
    peak_300d = float(df["High"].tail(300).max())
    drawdown_300d = round(((current_close - peak_300d) / peak_300d) * 100, 2)

    # Moving averages
    ma20_series = calculate_sma(df["Close"], 20)
    ma50_series = calculate_sma(df["Close"], 50)
    ma200_series = calculate_sma(df["Close"], 200)

    ma20 = round(float(ma20_series.dropna().iloc[-1]), 2) if not ma20_series.dropna().empty else current_close
    ma50 = round(float(ma50_series.dropna().iloc[-1]), 2) if not ma50_series.dropna().empty else current_close

    if len(df) >= 200 and not ma200_series.dropna().empty:
        ma200 = round(float(ma200_series.dropna().iloc[-1]), 2)
        ma200_slope = calculate_slope(ma200_series, 20)
    else:
        ma200 = None
        ma200_slope = None

    # Trend structure classification (HH-HL vs LH-LL)
    if len(swing_highs) >= 2 and len(swing_lows) >= 2:
        recent_sh = swing_highs[-1]
        prior_sh = swing_highs[-2]
        recent_sl = swing_lows[-1]
        prior_sl = swing_lows[-2]

        if recent_sh < prior_sh and recent_sl < prior_sl:
            trend_structure = "LH-LL"
            trend_desc = f"Lower Highs ({recent_sh:.2f} < {prior_sh:.2f}) & Lower Lows ({recent_sl:.2f} < {prior_sl:.2f})"
        elif recent_sh > prior_sh and recent_sl > prior_sl:
            trend_structure = "HH-HL"
            trend_desc = f"Higher Highs ({recent_sh:.2f} > {prior_sh:.2f}) & Higher Lows ({recent_sl:.2f} > {prior_sl:.2f})"
        else:
            trend_structure = "NEUTRAL"
            trend_desc = f"Mixed Pivots (Highs {prior_sh:.2f} -> {recent_sh:.2f}, Lows {prior_sl:.2f} -> {recent_sl:.2f})"
    else:
        trend_structure = "NEUTRAL"
        trend_desc = "Insufficient confirmed swing pivots for HH-HL / LH-LL structure"

    # Moving average stack
    if ma200 is not None:
        if current_close > ma20 > ma50 > ma200:
            ma_stack = "BULLISH_ALIGNMENT"
        elif current_close < ma20 < ma50 < ma200:
            ma_stack = "BEARISH_ALIGNMENT"
        else:
            ma_stack = "MIXED"
    else:
        if current_close > ma20 > ma50:
            ma_stack = "BULLISH_ALIGNMENT"
        elif current_close < ma20 < ma50:
            ma_stack = "BEARISH_ALIGNMENT"
        else:
            ma_stack = "MIXED"

    return MarketStructure(
        trend_structure=trend_structure,
        trend_description=trend_desc,
        nearest_support=round(nearest_support, 2),
        nearest_resistance=round(nearest_resistance, 2),
        drawdown_300d_pct=drawdown_300d,
        peak_300d_price=round(peak_300d, 2),
        ma20=ma20,
        ma50=ma50,
        ma200=ma200,
        ma200_slope_pct=ma200_slope,
        ma_stack_status=ma_stack,
    )


def analyze_vsa(df: pd.DataFrame) -> VsaMetrics:
    """Analyze Volume Spread Analysis (VSA), up/down volume ratio, and climaxes."""
    recent_20 = df.tail(20)
    up_vol = float(recent_20[recent_20["Close"] >= recent_20["Open"]]["Volume"].sum())
    down_vol = float(recent_20[recent_20["Close"] < recent_20["Open"]]["Volume"].sum())

    ratio = round(up_vol / max(1.0, down_vol), 2)
    if ratio > 1.25:
        part_status = "Dominant Buying Volume"
    elif ratio < 0.80:
        part_status = "Dominant Selling Volume"
    else:
        part_status = "Balanced Volume"

    avg_vol_20 = float(recent_20["Volume"].mean())
    last_vol = float(df["Volume"].iloc[-1])
    surge_ratio = round(last_vol / max(1.0, avg_vol_20), 2)

    recent_spreads = recent_20["High"] - recent_20["Low"]
    avg_spread = float(recent_spreads.mean())
    last_spread = float(df["High"].iloc[-1] - df["Low"].iloc[-1])
    is_down_bar = bool(df["Close"].iloc[-1] < df["Open"].iloc[-1])

    is_selling_climax = bool(surge_ratio >= 2.2 and is_down_bar and last_spread > avg_spread * 1.3)

    lower_shadow = float(min(df["Open"].iloc[-1], df["Close"].iloc[-1]) - df["Low"].iloc[-1])
    is_stopping_volume = bool(
        surge_ratio >= 1.7 and (last_spread < avg_spread * 0.85 or lower_shadow > last_spread * 0.5)
    )

    is_absorption = bool(surge_ratio >= 1.6 and not is_down_bar and df["Close"].iloc[-1] >= df["Open"].iloc[-1])

    return VsaMetrics(
        up_down_volume_ratio_20d=ratio,
        participation_status=part_status,
        is_selling_climax=is_selling_climax,
        is_stopping_volume=is_stopping_volume,
        is_absorption=is_absorption,
        volume_surge_ratio=surge_ratio,
    )


def classify_weinstein_stage(df: pd.DataFrame) -> StageInfo:
    """Classify the Stan Weinstein 4-Stage market phase with explicit pullback and unclear handling."""
    current_close = float(df["Close"].iloc[-1])
    ma20_series = calculate_sma(df["Close"], 20)
    ma50_series = calculate_sma(df["Close"], 50)
    ma200_series = calculate_sma(df["Close"], 200)

    ma20 = float(ma20_series.dropna().iloc[-1]) if not ma20_series.dropna().empty else current_close
    ma50 = float(ma50_series.dropna().iloc[-1]) if not ma50_series.dropna().empty else current_close

    has_ma200 = len(df) >= 200 and not ma200_series.dropna().empty
    ma200 = float(ma200_series.dropna().iloc[-1]) if has_ma200 else ma50
    ma200_slope = calculate_slope(ma200_series, 20) if has_ma200 else calculate_slope(ma50_series, 20)
    ma_label = "MA200" if has_ma200 else "MA50 (short history)"

    peak_300d = float(df["High"].tail(300).max())
    drawdown_pct = ((current_close - peak_300d) / peak_300d) * 100

    # Stage 4: Markdown / Downtrend
    if current_close < ma200 and (ma200_slope <= 0.2 or current_close < ma50 < ma200):
        confidence = 90 if current_close < ma20 < ma50 < ma200 else 75
        return StageInfo(
            stage_number=4,
            stage_name="Stage 4 - Markdown / Downtrend",
            bias="BEARISH",
            confidence_pct=confidence,
            description=(
                f"Price ({current_close:.2f}) is below {ma_label} ({ma200:.2f}, 20d slope {ma200_slope:+.2f}%) "
                f"and {drawdown_pct:.1f}% off its 300-day high ({peak_300d:.2f})."
            ),
        )

    # Stage 2: Advancing / Markup
    if current_close > ma200 and ma200_slope >= 0.2 and current_close > ma50:
        confidence = 90 if current_close > ma20 > ma50 > ma200 else 80
        return StageInfo(
            stage_number=2,
            stage_name="Stage 2 - Advancing / Markup",
            bias="BULLISH",
            confidence_pct=confidence,
            description=(
                f"Price ({current_close:.2f}) is above rising {ma_label} ({ma200:.2f}, slope {ma200_slope:+.2f}%) "
                f"and MA50 ({ma50:.2f})."
            ),
        )

    # Stage 2 Pullback: Uptrend above rising MA200 that has dipped below MA50
    if current_close > ma200 and ma200_slope >= 0.2 and current_close <= ma50:
        return StageInfo(
            stage_number=2,
            stage_name="Stage 2 - Uptrend Pullback",
            bias="BULLISH",
            confidence_pct=70,
            description=(
                f"Price ({current_close:.2f}) remains above rising {ma_label} ({ma200:.2f}, slope {ma200_slope:+.2f}%) "
                f"but has pulled back below MA50 ({ma50:.2f})."
            ),
        )

    # Stage 1: Accumulation / Base (only after meaningful prior drawdown and flat long-term MA)
    if abs(ma200_slope) < 0.6 and abs(current_close - ma200) / max(0.01, ma200) < 0.08 and drawdown_pct < -20.0:
        return StageInfo(
            stage_number=1,
            stage_name="Stage 1 - Accumulation / Base",
            bias="NEUTRAL",
            confidence_pct=70,
            description=(
                f"Price ({current_close:.2f}) is oscillating within 8% of flattening {ma_label} ({ma200:.2f}, "
                f"slope {ma200_slope:+.2f}%) after a {drawdown_pct:.1f}% drawdown."
            ),
        )

    # Stage 3: Distribution / Top
    if drawdown_pct > -15.0 and (current_close < ma50 or ma200_slope < 0.1):
        return StageInfo(
            stage_number=3,
            stage_name="Stage 3 - Distribution / Top",
            bias="BEARISH",
            confidence_pct=75,
            description=(
                f"Price ({current_close:.2f}) is within 15% of its 300-day peak ({peak_300d:.2f}) while "
                f"sitting below MA50 ({ma50:.2f}) or facing flat {ma_label} slope ({ma200_slope:+.2f}%)."
            ),
        )

    # Indeterminate / Unclear reading -> Stage 0 (NO SIGNAL, never a blind BUY)
    return StageInfo(
        stage_number=0,
        stage_name="Stage 0 - Unclear / Mixed Regime",
        bias="NEUTRAL",
        confidence_pct=40,
        description=(
            f"Unclear regime: price ({current_close:.2f}) vs MA50 ({ma50:.2f}) and {ma_label} ({ma200:.2f}, "
            f"slope {ma200_slope:+.2f}%) does not cleanly fit Stages 1-4."
        ),
    )


def _compute_position_size(
    entry_price: float,
    stop_loss: float,
    account_equity: float,
    ticker: str,
    risk_pct: float = 0.01,
    max_weight_pct: float = 0.08,
) -> tuple[int, int, float]:
    """Compute 1%-risk position size rounded to lot size and capped at 8% account weight."""
    if account_equity <= 0 or entry_price <= 0 or stop_loss >= entry_price:
        return 0, 0, 0.0

    risk_per_share = max(0.01, entry_price - stop_loss)
    max_risk_cash = account_equity * risk_pct
    risk_shares = max_risk_cash / risk_per_share
    cap_shares = (account_equity * max_weight_pct) / entry_price
    target_shares = min(risk_shares, cap_shares)

    upper = ticker.upper()
    lot_size = 100 if (upper.endswith(".JK") or upper.endswith(".SI")) else 1
    lots = int(target_shares // lot_size)
    shares = lots * lot_size
    pos_pct = round(((shares * entry_price) / account_equity) * 100.0, 2) if account_equity > 0 else 0.0
    return shares, lots, pos_pct


def generate_trade_plan(
    df: pd.DataFrame,
    stage: StageInfo,
    vsa: VsaMetrics | None = None,
    relative_strength: RelativeStrengthMetrics | None = None,
    account_equity: float | None = None,
    ticker: str = "",
) -> TradePlan:
    """Generate a volatility-adjusted, data-driven trade plan with 1%-risk position sizing."""
    current_price = round(float(df["Close"].iloc[-1]), 2)
    structure = analyze_market_structure(df)
    vsa_metrics = vsa or analyze_vsa(df)
    atr = calculate_atr(df, 14)
    vol_20d = calculate_realized_daily_vol(df["Close"], 20)
    s = structure.nearest_support
    r = structure.nearest_resistance

    # Default equity if caller didn't specify one
    upper = ticker.upper()
    if account_equity is None or account_equity <= 0:
        equity = 100_000_000.0 if upper.endswith(".JK") else 10_000.0
    else:
        equity = float(account_equity)

    # Reasonable 20-day volatility envelope for realistic target bounds
    max_20d_upside = current_price * min(0.30, max(0.05, 1.5 * vol_20d * math.sqrt(20)))

    if stage.stage_number == 0:
        return TradePlan(
            verdict="NO SIGNAL",
            current_price=current_price,
            buy_area_min=None,
            buy_area_max=None,
            stop_loss=None,
            target_1=None,
            target_2=None,
            risk_reward_ratio="N/A",
            atr_14=round(atr, 2),
            recommended_shares=None,
            recommended_lots=None,
            position_size_pct=None,
            risk_per_trade_pct=1.0,
            account_equity_assumed=equity,
            rationale=(
                f"No actionable signal: trend structure is {structure.trend_structure} with price ({current_price}) "
                f"between support {s} and resistance {r}. Wait for a clear Stage 2 breakout or base confirmation."
            ),
        )

    if stage.stage_number == 4:
        return TradePlan(
            verdict="AVOID",
            current_price=current_price,
            buy_area_min=None,
            buy_area_max=None,
            stop_loss=None,
            target_1=None,
            target_2=None,
            risk_reward_ratio="N/A",
            atr_14=round(atr, 2),
            recommended_shares=None,
            recommended_lots=None,
            position_size_pct=None,
            risk_per_trade_pct=1.0,
            account_equity_assumed=equity,
            rationale=(
                f"Capital preservation priority: Stage 4 Markdown with {structure.trend_structure} market structure "
                f"and price ({current_price}) below MA50 ({structure.ma50})"
                + (f" and MA200 ({structure.ma200})." if structure.ma200 is not None else ".")
                + f" Avoid new longs until a base forms above support {s}."
            ),
        )

    if stage.stage_number == 3:
        # Trailing stop must sit strictly below current_price
        raw_sl = min(structure.ma50 * 0.98, current_price - 1.5 * atr)
        if raw_sl >= current_price or raw_sl <= 0:
            raw_sl = max(0.01, current_price - 1.5 * atr)
        stop_loss = round(raw_sl, 2)
        if stop_loss >= current_price:
            stop_loss = round(max(0.01, current_price * 0.96), 2)

        t1 = round(r, 2) if r > current_price else None
        return TradePlan(
            verdict="TAKE PROFIT",
            current_price=current_price,
            buy_area_min=None,
            buy_area_max=None,
            stop_loss=stop_loss,
            target_1=t1,
            target_2=None,
            risk_reward_ratio="N/A",
            atr_14=round(atr, 2),
            recommended_shares=None,
            recommended_lots=None,
            position_size_pct=None,
            risk_per_trade_pct=1.0,
            account_equity_assumed=equity,
            rationale=(
                f"Stage 3 Distribution warning ({structure.trend_structure} structure): protect gains with a "
                f"trailing ATR stop at {stop_loss} (below current price {current_price}) and trim into strength."
            ),
        )

    if stage.stage_number == 1:
        # Stage 1 base: only actionable if CMF shows accumulation; otherwise HOLD/WAIT
        cmf_val = calculate_cmf(df, 20)
        if cmf_val < 0.05:
            return TradePlan(
                verdict="HOLD",
                current_price=current_price,
                buy_area_min=None,
                buy_area_max=None,
                stop_loss=None,
                target_1=round(r, 2) if r > current_price else None,
                target_2=None,
                risk_reward_ratio="N/A",
                atr_14=round(atr, 2),
                recommended_shares=None,
                recommended_lots=None,
                position_size_pct=None,
                risk_per_trade_pct=1.0,
                account_equity_assumed=equity,
                rationale=(
                    f"Stage 1 Base ({structure.trend_structure}): building range between support {s} and resistance {r}, "
                    f"but CMF ({cmf_val:+.2f}) does not yet confirm accumulation. Wait for breakout above {r}."
                ),
            )

        buy_min = round(s, 2)
        buy_max = round(min(current_price, s + 0.5 * atr) if current_price > s else s * 1.02, 2)
        if buy_max < buy_min:
            buy_max = round(buy_min * 1.01, 2)
        stop_loss = round(max(0.01, buy_min - 1.5 * atr), 2)
        t1 = round(min(max(r, buy_max + 1.5 * atr), current_price + max_20d_upside), 2)
        t2 = round(max(t1 + atr, current_price + 1.25 * max_20d_upside), 2)
        risk = buy_max - stop_loss
        reward = t1 - buy_max
        rr_str = f"1:{round(reward / max(0.01, risk), 1)}" if risk > 0 and reward > 0 else "N/A"
        shares, lots, pos_pct = _compute_position_size(buy_max, stop_loss, equity, ticker)

        return TradePlan(
            verdict="BUY ON WEAKNESS",
            current_price=current_price,
            buy_area_min=buy_min,
            buy_area_max=buy_max,
            stop_loss=stop_loss,
            target_1=t1,
            target_2=t2,
            risk_reward_ratio=rr_str,
            atr_14=round(atr, 2),
            recommended_shares=shares,
            recommended_lots=lots,
            position_size_pct=pos_pct,
            risk_per_trade_pct=1.0,
            account_equity_assumed=equity,
            rationale=(
                f"Stage 1 Base with positive CMF ({cmf_val:+.2f}): support at {s}, resistance at {r}. "
                f"ATR-based stop at {stop_loss} (1.5x ATR={atr:.2f}) sizes position at {pos_pct:.1f}% of equity for 1% risk."
            ),
        )

    # Stage 2 (Advancing / Markup or Uptrend Pullback)
    rs_ok = relative_strength is None or relative_strength.alpha_pct > 0.0
    vol_surge_ok = vsa_metrics.volume_surge_ratio >= 1.5
    near_breakout = current_price >= r * 0.98

    if near_breakout:
        if rs_ok and vol_surge_ok:
            verdict = "BUY ON BREAKOUT"
            buy_min = round(r, 2)
            buy_max = round(min(r * 1.02, r + 0.5 * atr), 2)
            stop_loss = round(max(0.01, buy_min - 1.5 * atr), 2)
            t1 = round(min(max(r + 1.5 * atr, buy_max + 2.0 * atr), current_price + max_20d_upside), 2)
            t2 = round(max(t1 + atr, current_price + 1.35 * max_20d_upside), 2)
            risk = buy_max - stop_loss
            reward = t1 - buy_max
            rr_str = f"1:{round(reward / max(0.01, risk), 1)}" if risk > 0 and reward > 0 else "N/A"
            shares, lots, pos_pct = _compute_position_size(buy_max, stop_loss, equity, ticker)

            return TradePlan(
                verdict=verdict,
                current_price=current_price,
                buy_area_min=buy_min,
                buy_area_max=buy_max,
                stop_loss=stop_loss,
                target_1=t1,
                target_2=t2,
                risk_reward_ratio=rr_str,
                atr_14=round(atr, 2),
                recommended_shares=shares,
                recommended_lots=lots,
                position_size_pct=pos_pct,
                risk_per_trade_pct=1.0,
                account_equity_assumed=equity,
                rationale=(
                    f"Confirmed Stage 2 Breakout ({structure.trend_structure}): volume surge {vsa_metrics.volume_surge_ratio:.2f}x "
                    f"(>=1.5x) and positive benchmark relative return. ATR stop at {stop_loss} ({pos_pct:.1f}% size for 1% risk)."
                ),
            )
        else:
            # Near resistance without Weinstein volume + RS confirmation -> HOLD
            missing = []
            if not vol_surge_ok:
                missing.append(f"volume surge {vsa_metrics.volume_surge_ratio:.2f}x < 1.5x")
            if not rs_ok and relative_strength is not None:
                missing.append(f"excess return {relative_strength.alpha_pct:+.2f}% <= 0%")
            stop_loss = round(max(0.01, current_price - 1.5 * atr), 2)
            return TradePlan(
                verdict="HOLD",
                current_price=current_price,
                buy_area_min=None,
                buy_area_max=None,
                stop_loss=stop_loss,
                target_1=round(min(r + atr, current_price + max_20d_upside), 2),
                target_2=None,
                risk_reward_ratio="N/A",
                atr_14=round(atr, 2),
                recommended_shares=None,
                recommended_lots=None,
                position_size_pct=None,
                risk_per_trade_pct=1.0,
                account_equity_assumed=equity,
                rationale=(
                    f"Stage 2 near resistance {r}, but breakout confirmation is incomplete ({', '.join(missing)}). "
                    f"Hold existing positions with ATR trailing stop at {stop_loss}; wait for volume + RS confirmation."
                ),
            )

    # Stage 2 pullback / entry on weakness toward support or MA50
    verdict = "BUY ON WEAKNESS"
    buy_min = round(s, 2)
    buy_max = round((s + current_price) / 2.0, 2)
    if buy_max < buy_min:
        buy_max = round(buy_min * 1.01, 2)
    stop_loss = round(max(0.01, buy_min - 1.5 * atr), 2)
    t1 = round(min(max(r, buy_max + 1.5 * atr), current_price + max_20d_upside), 2)
    t2 = round(max(t1 + atr, current_price + 1.35 * max_20d_upside), 2)
    risk = buy_max - stop_loss
    reward = t1 - buy_max
    rr_str = f"1:{round(reward / max(0.01, risk), 1)}" if risk > 0 and reward > 0 else "N/A"
    shares, lots, pos_pct = _compute_position_size(buy_max, stop_loss, equity, ticker)

    return TradePlan(
        verdict=verdict,
        current_price=current_price,
        buy_area_min=buy_min,
        buy_area_max=buy_max,
        stop_loss=stop_loss,
        target_1=t1,
        target_2=t2,
        risk_reward_ratio=rr_str,
        atr_14=round(atr, 2),
        recommended_shares=shares,
        recommended_lots=lots,
        position_size_pct=pos_pct,
        risk_per_trade_pct=1.0,
        account_equity_assumed=equity,
        rationale=(
            f"{stage.stage_name} ({structure.trend_structure}): accumulate on pullback into {buy_min}-{buy_max} "
            f"above support {s}. Volatility-adjusted stop at {stop_loss} (1.5x ATR={atr:.2f}) yields "
            f"{pos_pct:.1f}% position size for 1% account risk."
        ),
    )


def generate_scenarios(
    df: pd.DataFrame,
    benchmark_df: pd.DataFrame | None = None,
) -> list[ScenarioProjection]:
    """Generate 3 conditional 20-bar scenarios with deduplicated evidence scores and vol-scaled targets."""
    current_price = float(df["Close"].iloc[-1])
    structure = analyze_market_structure(df)
    vsa = analyze_vsa(df)
    rsi = calculate_rsi(df["Close"])
    _, _, macd_hist = calculate_macd(df["Close"])
    cmf = calculate_cmf(df)
    vol_20d = calculate_realized_daily_vol(df["Close"], 20)

    bull_factors: list[str] = []
    bear_factors: list[str] = []
    side_factors: list[str] = []

    # Pillar 1: Long-Term Trend (MA200 position & slope)
    if structure.ma200 is not None:
        slope = structure.ma200_slope_pct or 0.0
        if current_price > structure.ma200 and slope > 0.2:
            bull_factors.append(f"Price ({current_price:.2f}) above rising MA200 ({structure.ma200:.2f}, {slope:+.2f}%)")
        elif current_price < structure.ma200 and slope < -0.2:
            bear_factors.append(f"Price ({current_price:.2f}) below declining MA200 ({structure.ma200:.2f}, {slope:+.2f}%)")
        else:
            side_factors.append(f"MA200 ({structure.ma200:.2f}) slope is flat/mixed ({slope:+.2f}%)")
    else:
        if current_price > structure.ma50:
            bull_factors.append(f"Price ({current_price:.2f}) holding above MA50 ({structure.ma50:.2f})")
        else:
            bear_factors.append(f"Price ({current_price:.2f}) trading below MA50 ({structure.ma50:.2f})")

    # Pillar 2: Market Structure (Swings)
    if structure.trend_structure == "HH-HL":
        bull_factors.append(f"Bullish swing structure: {structure.trend_description}")
    elif structure.trend_structure == "LH-LL":
        bear_factors.append(f"Bearish swing structure: {structure.trend_description}")
    else:
        side_factors.append(f"Rangebound pivots between support {structure.nearest_support} and resistance {structure.nearest_resistance}")

    # Pillar 3: Volume & Money Flow (CMF + VSA combined as 1 independent pillar)
    if cmf >= 0.05 and vsa.up_down_volume_ratio_20d >= 1.15:
        bull_factors.append(f"Positive volume flow (CMF {cmf:+.2f}, Up/Down Vol {vsa.up_down_volume_ratio_20d:.2f}x)")
    elif cmf <= -0.05 and vsa.up_down_volume_ratio_20d <= 0.85:
        bear_factors.append(f"Negative volume flow (CMF {cmf:+.2f}, Up/Down Vol {vsa.up_down_volume_ratio_20d:.2f}x)")
    else:
        side_factors.append(f"Mixed volume flow (CMF {cmf:+.2f}, Up/Down Vol {vsa.up_down_volume_ratio_20d:.2f}x)")

    # Pillar 4: Momentum (RSI + MACD combined as 1 independent pillar)
    if rsi > 52 and macd_hist > 0:
        bull_factors.append(f"Positive momentum (RSI {rsi:.1f}, MACD hist {macd_hist:+.3f})")
    elif rsi < 48 and macd_hist < 0:
        bear_factors.append(f"Negative momentum (RSI {rsi:.1f}, MACD hist {macd_hist:+.3f})")
    else:
        side_factors.append(f"Divergent/neutral momentum (RSI {rsi:.1f}, MACD hist {macd_hist:+.3f})")

    # Pillar 5: Relative Strength vs Benchmark (if available)
    if benchmark_df is not None and len(benchmark_df) >= 20 and len(df) >= 20:
        s_ret = ((float(df["Close"].iloc[-1]) - float(df["Close"].iloc[-20])) / float(df["Close"].iloc[-20])) * 100
        b_ret = ((float(benchmark_df["Close"].iloc[-1]) - float(benchmark_df["Close"].iloc[-20])) / float(benchmark_df["Close"].iloc[-20])) * 100
        excess = round(s_ret - b_ret, 2)
        if excess >= 2.0:
            bull_factors.append(f"Outperforming local index by {excess:+.2f}% over 20 bars")
        elif excess <= -2.0:
            bear_factors.append(f"Underperforming local index by {excess:+.2f}% over 20 bars")
        else:
            side_factors.append(f"Tracking index closely ({excess:+.2f}% 20-bar spread)")

    # Evidence scores across independent pillars (sum = 100, NOT calibrated probabilities)
    n_bull = len(bull_factors)
    n_bear = len(bear_factors)
    n_side = max(1, len(side_factors))
    total_score = n_bull + n_bear + n_side

    score_bull = int(round((n_bull / total_score) * 100))
    score_bear = int(round((n_bear / total_score) * 100))
    score_side = 100 - (score_bull + score_bear)

    if score_side < 10:
        diff = 10 - score_side
        score_side = 10
        if score_bear >= score_bull:
            score_bear = max(5, score_bear - diff)
        else:
            score_bull = max(5, score_bull - diff)
    if score_bull < 5:
        score_bull = 5
    if score_bear < 5:
        score_bear = 5

    # Normalize to exact 100
    total_norm = score_bull + score_bear + score_side
    if total_norm != 100:
        score_side += 100 - total_norm

    r = structure.nearest_resistance
    s = structure.nearest_support

    # Volatility-scaled 20-bar targets: E[move_20d] ~= 1.25 * daily_vol * sqrt(20), bounded [3%, 35%]
    expected_20d_move = min(0.35, max(0.03, 1.25 * vol_20d * math.sqrt(20)))
    target_bull = round(current_price * (1.0 + expected_20d_move), 2)
    target_bear = round(max(0.01, current_price * (1.0 - expected_20d_move)), 2)
    target_side = round(min(target_bull * 0.98, max(target_bear * 1.02, (s + r) / 2.0)), 2)

    return [
        ScenarioProjection(
            name="Bullish Breakout / Continuation",
            direction="UP",
            probability_pct=score_bull,
            evidence_score=score_bull,
            is_calibrated_probability=False,
            trigger_condition=f"Daily close confirmed above resistance pivot {r}",
            price_target=target_bull,
            price_target_pct=round(((target_bull - current_price) / current_price) * 100, 2),
            supporting_factors=bull_factors or [f"No active bullish pillars; requires break above {r}"],
            opposing_factors=bear_factors,
        ),
        ScenarioProjection(
            name="Bearish Continuation",
            direction="DOWN",
            probability_pct=score_bear,
            evidence_score=score_bear,
            is_calibrated_probability=False,
            trigger_condition=f"Daily close below support pivot {s}",
            price_target=target_bear,
            price_target_pct=round(((target_bear - current_price) / current_price) * 100, 2),
            supporting_factors=bear_factors or [f"No active bearish pillars; breakdown risk below {s}"],
            opposing_factors=bull_factors,
        ),
        ScenarioProjection(
            name="Base Consolidation",
            direction="SIDEWAYS",
            probability_pct=score_side,
            evidence_score=score_side,
            is_calibrated_probability=False,
            trigger_condition=f"Rangebound trading between support {s} and resistance {r}",
            price_target=target_side,
            price_target_pct=round(((target_side - current_price) / current_price) * 100, 2),
            supporting_factors=side_factors,
            opposing_factors=[f"Directional breakout above {r} or breakdown below {s}"],
        ),
    ]


def calculate_kalman_beta(
    stock_closes: pd.Series, benchmark_closes: pd.Series
) -> tuple[float, str, float]:
    """Calculate dynamic beta and decoupling score using a date-aligned 1D state-space Kalman Filter."""
    if len(stock_closes) < 10 or len(benchmark_closes) < 10:
        return 1.0, "STABLE", 0.0

    # Date-align both series by calendar date so cross-market holidays do not misalign returns
    s_norm = _normalize_date_index(stock_closes.astype(float))
    b_norm = _normalize_date_index(benchmark_closes.astype(float))
    aligned = pd.concat([s_norm.rename("stock"), b_norm.rename("bench")], axis=1).dropna()

    if len(aligned) < 10:
        # Fallback if synthetic test series do not share calendar dates
        min_len = min(len(stock_closes), len(benchmark_closes))
        s_sub = stock_closes.iloc[-min_len:].values.astype(float)
        b_sub = benchmark_closes.iloc[-min_len:].values.astype(float)
    else:
        s_sub = aligned["stock"].values.astype(float)
        b_sub = aligned["bench"].values.astype(float)

    s_ret = np.diff(s_sub) / np.where(s_sub[:-1] == 0, 1.0, s_sub[:-1])
    b_ret = np.diff(b_sub) / np.where(b_sub[:-1] == 0, 1.0, b_sub[:-1])

    if len(s_ret) < 5 or float(np.std(b_ret)) == 0.0:
        return 1.0, "STABLE", 0.0

    beta_hat = 1.0
    p = 1.0
    q = 1e-4
    r = 1e-3

    beta_history: list[float] = []
    residuals: list[float] = []

    for t in range(len(s_ret)):
        x_t = float(b_ret[t])
        y_t = float(s_ret[t])

        beta_pred = beta_hat
        p_pred = p + q

        e_t = y_t - x_t * beta_pred
        residuals.append(e_t)
        s_t = (x_t ** 2) * p_pred + r

        k_t = (p_pred * x_t) / s_t if s_t > 0 else 0.0

        beta_hat = beta_pred + k_t * e_t
        p = (1.0 - k_t * x_t) * p_pred
        beta_history.append(beta_hat)

    final_beta = round(float(beta_hat), 2)

    if len(beta_history) >= 10:
        prev_beta = beta_history[-10]
        if final_beta - prev_beta > 0.15:
            drift = "BETA_EXPANDING"
        elif prev_beta - final_beta > 0.15:
            drift = "BETA_DEFENSIVE"
        else:
            drift = "STABLE"
    else:
        drift = "STABLE"

    var_total = float(np.var(s_ret))
    var_resid = float(np.var(residuals))
    if var_total > 0:
        decoupling_pct = min(100.0, max(0.0, round((var_resid / var_total) * 100, 1)))
    else:
        decoupling_pct = 0.0

    return final_beta, drift, decoupling_pct


def generate_technical_desk_report(
    ticker: str,
    company_name: str,
    df: pd.DataFrame,
    benchmark_df: pd.DataFrame | None = None,
    currency: str | None = None,
    benchmark_name: str | None = None,
    benchmark_ticker: str | None = None,
    account_equity: float | None = None,
) -> AnalysisDeskResponse:
    """Generate complete institutional Stock Desk report."""
    cache_key = f"{ticker.upper()}:{account_equity or 'default'}"
    if cache_key in _desk_cache:
        return _desk_cache[cache_key]

    current_price = round(float(df["Close"].iloc[-1]), 2)
    as_of_date = df.index[-1].strftime("%Y-%m-%d") if hasattr(df.index[-1], "strftime") else str(df.index[-1])

    # Determine local benchmark
    is_idx = ticker.upper().endswith(".JK")
    is_sgx = ticker.upper().endswith(".SI")

    if benchmark_ticker:
        bench_ticker = benchmark_ticker
        bench_name = benchmark_name or ("IHSG" if is_idx else ("Straits Times Index" if is_sgx else "S&P 500"))
    elif is_idx:
        bench_ticker = "^JKSE"
        bench_name = "IHSG"
    elif is_sgx:
        bench_ticker = "^STI"
        bench_name = "Straits Times Index"
    else:
        bench_ticker = "^GSPC"
        bench_name = "S&P 500"

    stock_1m = 0.0
    bench_1m = 0.0
    if len(df) >= 20:
        c_now = float(df["Close"].iloc[-1])
        c_20 = float(df["Close"].iloc[-20])
        stock_1m = round(((c_now - c_20) / c_20) * 100, 2) if c_20 > 0 else 0.0

    if benchmark_df is not None and len(benchmark_df) >= 20:
        b_now = float(benchmark_df["Close"].iloc[-1])
        b_20 = float(benchmark_df["Close"].iloc[-20])
        bench_1m = round(((b_now - b_20) / b_20) * 100, 2) if b_20 > 0 else 0.0

    alpha = round(stock_1m - bench_1m, 2)
    rs_rating = "OUTPERFORMING" if alpha >= 3.0 else ("UNDERPERFORMING" if alpha <= -3.0 else "IN_LINE")

    k_beta, k_drift, k_decouple = (
        calculate_kalman_beta(df["Close"], benchmark_df["Close"])
        if benchmark_df is not None and len(benchmark_df) >= 10
        else (1.0, "STABLE", 0.0)
    )

    relative_strength = RelativeStrengthMetrics(
        benchmark_ticker=bench_ticker,
        benchmark_name=bench_name,
        stock_1m_return_pct=stock_1m,
        benchmark_1m_return_pct=bench_1m,
        alpha_pct=alpha,
        rating=rs_rating,
        kalman_beta=k_beta,
        kalman_beta_drift=k_drift,
        decoupling_score=k_decouple,
    )

    # Core Analysis
    stage = classify_weinstein_stage(df)
    structure = analyze_market_structure(df)
    vsa = analyze_vsa(df)
    scenarios = generate_scenarios(df, benchmark_df=benchmark_df)
    trade_plan = generate_trade_plan(
        df,
        stage,
        vsa=vsa,
        relative_strength=relative_strength,
        account_equity=account_equity,
        ticker=ticker,
    )

    # Momentum Metrics
    rsi_val = calculate_rsi(df["Close"], 14)
    rsi_status = "OVERBOUGHT" if rsi_val >= 70 else ("OVERSOLD" if rsi_val <= 30 else "NEUTRAL")

    macd_line, macd_signal, macd_hist = calculate_macd(df["Close"])
    macd_bias = "BULLISH" if macd_hist >= 0 else "BEARISH"

    adx_val = calculate_adx(df, 14)
    trend_strength = "STRONG_TREND" if adx_val >= 25 else ("MODERATE_TREND" if adx_val >= 18 else "WEAK_RANGE")

    stoch_k, stoch_d = calculate_stochastic(df, 14, 3)
    cmf_val = calculate_cmf(df, 20)
    cmf_status = "NET_INFLOW" if cmf_val >= 0.05 else ("NET_OUTFLOW" if cmf_val <= -0.05 else "NEUTRAL")

    momentum = MomentumMetrics(
        rsi_14=rsi_val,
        rsi_status=rsi_status,
        macd_line=macd_line,
        macd_signal=macd_signal,
        macd_histogram=macd_hist,
        macd_bias=macd_bias,
        adx_14=adx_val,
        trend_strength=trend_strength,
        stoch_k=stoch_k,
        stoch_d=stoch_d,
        cmf_20=cmf_val,
        cmf_status=cmf_status,
    )

    # Mindset Guardrails tailored to phase
    if stage.stage_number == 4:
        guardrail = (
            "Mindset Rule #1: Capital preservation takes precedence over bottom fishing. "
            "In Stage 4 Markdown, do not average down on a losing position without confirmed base structure."
        )
    elif stage.stage_number == 2:
        guardrail = (
            "Mindset Rule #1: Follow the trend with discipline. Honor pre-planned ATR stop losses "
            "and cap position risk at 1% of account equity."
        )
    elif stage.stage_number == 3:
        guardrail = (
            "Mindset Rule #1: Protect unrealized gains. Tighten trailing stops and avoid adding exposure near cyclical tops."
        )
    elif stage.stage_number == 1:
        guardrail = (
            "Mindset Rule #1: Exercise patience during base building. Wait for volume and relative-strength confirmation."
        )
    else:
        guardrail = (
            "Mindset Rule #1: When trend signals are unclear, staying in cash is an active position. Never force trades on mixed data."
        )

    if currency is None:
        if is_idx:
            currency = "IDR"
        elif is_sgx:
            currency = "SGD"
        elif ticker.upper().endswith(".T"):
            currency = "JPY"
        elif ticker.upper().endswith(".L"):
            currency = "GBP"
        else:
            currency = "USD"

    report = AnalysisDeskResponse(
        ticker=ticker.upper(),
        company_name=company_name,
        current_price=current_price,
        currency=currency,
        as_of_date=as_of_date,
        stage=stage,
        trade_plan=trade_plan,
        scenarios=scenarios,
        market_structure=structure,
        vsa=vsa,
        momentum=momentum,
        relative_strength=relative_strength,
        mindset_guardrail=guardrail,
    )

    _desk_cache[cache_key] = report
    return report


def _market_timezone_bucket(ticker: str) -> str:
    t = ticker.upper()
    if t.endswith(".JK"):
        return "ASIA_IDX"
    if t.endswith(".SI"):
        return "ASIA_SGX"
    if t.endswith(".T"):
        return "ASIA_JP"
    if t.endswith(".L"):
        return "EUROPE_UK"
    return "US"


def calculate_watchlist_correlation(
    tickers: list[str],
    frequency: str = "auto",
) -> WatchlistCorrelationResponse:
    """Compute empirical and Marchenko-Pastur denoised correlation matrix.

    Uses weekly Friday-aligned returns automatically when mixing asynchronous
    market timezones (e.g., US + IDX/SGX) so asynchronous closes do not understate correlation.
    """
    from app.services import yahoo_finance as yf_service

    clean_tickers = [t.strip().upper() for t in tickers if t.strip()][:16]
    if len(clean_tickers) < 3:
        clean_tickers = ["AAPL", "NVDA", "MSFT", "AMZN", "BBCA.JK", "BBRI.JK", "TLKM.JK", "ASII.JK"]

    tz_buckets = {_market_timezone_bucket(t) for t in clean_tickers}
    is_mixed_tz = len(tz_buckets) > 1
    freq_used = "weekly" if (frequency == "weekly" or (frequency == "auto" and is_mixed_tz)) else "daily"

    closes_dict: dict[str, pd.Series] = {}
    valid_tickers: list[str] = []

    for t in clean_tickers:
        try:
            hist = yf_service.get_history(t, "1y")
            if not hist or not hist.data or len(hist.data) < 20:
                hist = yf_service.get_history(t, "3m")
            if not hist or not hist.data or len(hist.data) < 8:
                hist = yf_service.get_history(t, "1m")

            if hist and hist.data and len(hist.data) >= 8:
                dates = pd.to_datetime([p.timestamp for p in hist.data])
                if getattr(dates, "tz", None) is not None:
                    dates = dates.tz_localize(None)
                s = pd.Series([float(p.close) for p in hist.data], index=dates.normalize())
                s = s[~s.index.duplicated(keep="last")].sort_index()
                if freq_used == "weekly":
                    s = s.resample("W-FRI").last().dropna()
                if len(s) >= 6:
                    closes_dict[t] = s
                    valid_tickers.append(t)
        except Exception:
            continue

    if len(valid_tickers) < 2:
        n = max(2, len(clean_tickers))
        ident = np.eye(n).tolist()
        return WatchlistCorrelationResponse(
            tickers=clean_tickers[:n],
            raw_correlation=ident,
            denoised_correlation=ident,
            lambda_plus=2.0,
            signal_count=1,
            noise_count=n - 1,
            frequency_used=freq_used,
            is_mixed_timezone=is_mixed_tz,
            interpretation="Insufficient historical data points to compute correlation matrix.",
        )

    # Date-align closes and compute synchronous returns
    aligned_closes = pd.DataFrame(closes_dict).sort_index().ffill().dropna()
    if len(aligned_closes) < 5:
        min_len = min(len(s) for s in closes_dict.values())
        X_closes = np.column_stack([closes_dict[t].iloc[-min_len:].values for t in valid_tickers])
        ret_df = pd.DataFrame(X_closes, columns=valid_tickers).pct_change().dropna()
    else:
        ret_df = aligned_closes[valid_tickers].pct_change().dropna()

    if len(ret_df) < 3:
        n = len(valid_tickers)
        ident = np.eye(n).tolist()
        return WatchlistCorrelationResponse(
            tickers=valid_tickers,
            raw_correlation=ident,
            denoised_correlation=ident,
            lambda_plus=2.0,
            signal_count=1,
            noise_count=n - 1,
            frequency_used=freq_used,
            is_mixed_timezone=is_mixed_tz,
            interpretation="Insufficient overlapping dates to compute correlation matrix.",
        )

    X = ret_df.values.astype(float)
    T, N = X.shape

    raw_corr = np.corrcoef(X, rowvar=False)
    raw_corr = np.nan_to_num(raw_corr, nan=0.0, posinf=1.0, neginf=-1.0)
    np.fill_diagonal(raw_corr, 1.0)

    q = T / N if N > 0 else 1.0
    sigma2 = 1.0
    lambda_plus = sigma2 * (1.0 + np.sqrt(1.0 / q)) ** 2

    eigenvals, eigenvecs = np.linalg.eigh(raw_corr)
    idx = np.argsort(eigenvals)[::-1]
    eigenvals = eigenvals[idx]
    eigenvecs = eigenvecs[:, idx]

    is_signal = eigenvals > lambda_plus
    signal_count = int(np.sum(is_signal))
    noise_count = int(N - signal_count)

    clean_vals = eigenvals.copy()
    if noise_count > 0:
        mean_noise = float(np.mean(eigenvals[~is_signal]))
        clean_vals[~is_signal] = mean_noise

    clean_corr = eigenvecs @ np.diag(clean_vals) @ eigenvecs.T
    clean_corr = np.nan_to_num(clean_corr, nan=0.0)

    diag_elements = np.maximum(np.diag(clean_corr), 1e-8)
    inv_sqrt = np.diag(1.0 / np.sqrt(diag_elements))
    clean_corr = inv_sqrt @ clean_corr @ inv_sqrt
    np.fill_diagonal(clean_corr, 1.0)
    clean_corr = np.clip(clean_corr, -1.0, 1.0)

    freq_note = "Weekly (Fri-aligned) returns used for mixed-timezone markets." if freq_used == "weekly" else "Daily aligned returns used."
    interpretation = (
        f"{freq_note} Raw empirical matrix recommended for small universes (N={N}); "
        f"RMT Marchenko-Pastur cutoff λ+ = {round(lambda_plus, 2)} flags {signal_count} signal eigenvalue(s) and {noise_count} noise factor(s)."
    )

    return WatchlistCorrelationResponse(
        tickers=valid_tickers,
        raw_correlation=[[round(float(v), 3) for v in row] for row in raw_corr],
        denoised_correlation=[[round(float(v), 3) for v in row] for row in clean_corr],
        lambda_plus=round(float(lambda_plus), 3),
        signal_count=signal_count,
        noise_count=noise_count,
        frequency_used=freq_used,
        is_mixed_timezone=is_mixed_tz,
        interpretation=interpretation,
    )


def run_technical_desk_backtest(
    ticker: str,
    df: pd.DataFrame,
    benchmark_df: pd.DataFrame | None = None,
    initial_capital: float = 100_000.0,
    warmup_bars: int = 200,
) -> BacktestResponse:
    """Walk-forward zero-lookahead backtest of Technical Desk signals vs Buy-and-Hold benchmark.

    At bar `i` (close), evaluates `df.iloc[:i+1]` with causal swing pivots (`i+5` confirmation),
    ATR stop losses, Weinstein breakout checks (volume surge + positive RS), and 1%-risk sizing
    (capped at 8% position weight). Orders execute at bar `i+1` Open.
    """
    upper = ticker.upper()
    is_idx = upper.endswith(".JK")
    is_sgx = upper.endswith(".SI")
    bench_ticker = "^JKSE" if is_idx else ("^STI" if is_sgx else "^GSPC")

    if len(df) <= warmup_bars + 5:
        warmup_bars = max(60, min(len(df) // 2, len(df) - 10))

    if len(df) < warmup_bars + 2:
        raise ValueError(f"Insufficient bars ({len(df)}) for walk-forward backtest")

    fee_buy = 0.0015 if is_idx else (0.0008 if is_sgx else 0.0)
    fee_sell = 0.0025 if is_idx else (0.0008 if is_sgx else 0.0)

    # Date-align benchmark if provided
    bench_aligned: pd.Series | None = None
    if benchmark_df is not None and len(benchmark_df) >= 20:
        b_norm = _normalize_date_index(benchmark_df["Close"].astype(float))
        s_dates = pd.to_datetime(df.index)
        if getattr(s_dates, "tz", None) is not None:
            s_dates = s_dates.tz_localize(None)
        bench_aligned = b_norm.reindex(s_dates.normalize(), method="ffill")

    cash = float(initial_capital)
    shares_held = 0
    entry_price = 0.0
    entry_date = ""
    entry_verdict = ""
    stop_loss = 0.0
    pos_pct_at_entry = 0.0
    entry_cost_total = 0.0

    trades: list[BacktestTradeRecord] = []
    equity_curve: list[dict[str, float | str]] = []
    daily_equities: list[float] = []

    start_close = float(df["Close"].iloc[warmup_bars])
    start_bench = float(bench_aligned.iloc[warmup_bars]) if bench_aligned is not None and not pd.isna(bench_aligned.iloc[warmup_bars]) else start_close

    for i in range(warmup_bars, len(df) - 1):
        bar_date = df.index[i].strftime("%Y-%m-%d") if hasattr(df.index[i], "strftime") else str(df.index[i])
        next_date = df.index[i + 1].strftime("%Y-%m-%d") if hasattr(df.index[i + 1], "strftime") else str(df.index[i + 1])
        close_i = float(df["Close"].iloc[i])
        next_open = float(df["Open"].iloc[i + 1])
        low_i = float(df["Low"].iloc[i])

        # Mark-to-market equity at bar i close
        equity_i = cash + shares_held * close_i
        daily_equities.append(equity_i)
        bench_val = (
            float(bench_aligned.iloc[i])
            if bench_aligned is not None and not pd.isna(bench_aligned.iloc[i]) and start_bench > 0
            else close_i
        )
        bench_equity_i = initial_capital * (bench_val / (start_bench if bench_aligned is not None else start_close))
        equity_curve.append(
            {
                "date": bar_date,
                "strategy_equity": round(equity_i, 2),
                "benchmark_equity": round(bench_equity_i, 2),
            }
        )

        # Check stop loss hit intrabar if in position
        if shares_held > 0 and low_i <= stop_loss:
            exit_px = min(close_i, stop_loss) if next_open > 0 else stop_loss
            gross_exit = shares_held * exit_px
            fee = gross_exit * fee_sell
            net_proceeds = gross_exit - fee
            pnl = net_proceeds - entry_cost_total
            ret_pct = (pnl / entry_cost_total) * 100.0 if entry_cost_total > 0 else 0.0
            cash += net_proceeds
            trades.append(
                BacktestTradeRecord(
                    entry_date=entry_date,
                    exit_date=bar_date,
                    verdict=entry_verdict,
                    entry_price=round(entry_price, 2),
                    exit_price=round(exit_px, 2),
                    stop_loss=round(stop_loss, 2),
                    shares=shares_held,
                    position_pct=pos_pct_at_entry,
                    return_pct=round(ret_pct, 2),
                    pnl=round(pnl, 2),
                    exit_reason="STOP_LOSS",
                )
            )
            shares_held = 0
            continue

        # Causal slice up to bar i (strictly zero lookahead)
        sub_df = df.iloc[: i + 1]
        sub_bench = None
        if bench_aligned is not None:
            b_slice = bench_aligned.iloc[: i + 1].dropna()
            if len(b_slice) >= 20:
                sub_bench = pd.DataFrame({"Close": b_slice})

        stage = classify_weinstein_stage(sub_df)
        vsa = analyze_vsa(sub_df)

        rs_metrics = None
        if sub_bench is not None and len(sub_df) >= 20:
            s_1m = ((float(sub_df["Close"].iloc[-1]) - float(sub_df["Close"].iloc[-20])) / float(sub_df["Close"].iloc[-20])) * 100
            b_1m = ((float(sub_bench["Close"].iloc[-1]) - float(sub_bench["Close"].iloc[-20])) / float(sub_bench["Close"].iloc[-20])) * 100
            alpha_val = round(s_1m - b_1m, 2)
            rs_metrics = RelativeStrengthMetrics(
                benchmark_ticker=bench_ticker,
                benchmark_name=bench_ticker,
                stock_1m_return_pct=round(s_1m, 2),
                benchmark_1m_return_pct=round(b_1m, 2),
                alpha_pct=alpha_val,
                rating="OUTPERFORMING" if alpha_val >= 3 else ("UNDERPERFORMING" if alpha_val <= -3 else "IN_LINE"),
            )

        plan = generate_trade_plan(
            sub_df,
            stage,
            vsa=vsa,
            relative_strength=rs_metrics,
            account_equity=equity_i,
            ticker=ticker,
        )

        # Exit logic at next bar's Open on Stage 3 TAKE PROFIT or Stage 4 AVOID
        if shares_held > 0 and plan.verdict in ("AVOID", "TAKE PROFIT"):
            gross_exit = shares_held * next_open
            fee = gross_exit * fee_sell
            net_proceeds = gross_exit - fee
            pnl = net_proceeds - entry_cost_total
            ret_pct = (pnl / entry_cost_total) * 100.0 if entry_cost_total > 0 else 0.0
            cash += net_proceeds
            trades.append(
                BacktestTradeRecord(
                    entry_date=entry_date,
                    exit_date=next_date,
                    verdict=entry_verdict,
                    entry_price=round(entry_price, 2),
                    exit_price=round(next_open, 2),
                    stop_loss=round(stop_loss, 2),
                    shares=shares_held,
                    position_pct=pos_pct_at_entry,
                    return_pct=round(ret_pct, 2),
                    pnl=round(pnl, 2),
                    exit_reason=plan.verdict,
                )
            )
            shares_held = 0
        # Entry logic at next bar's Open
        elif shares_held == 0 and plan.verdict in ("BUY ON BREAKOUT", "BUY ON WEAKNESS") and plan.stop_loss is not None:
            shares_to_buy, _, pos_pct = _compute_position_size(next_open, plan.stop_loss, equity_i, ticker)
            if shares_to_buy > 0:
                gross_cost = shares_to_buy * next_open
                fee = gross_cost * fee_buy
                total_cost = gross_cost + fee
                if total_cost <= cash:
                    cash -= total_cost
                    shares_held = shares_to_buy
                    entry_price = next_open
                    entry_date = next_date
                    entry_verdict = plan.verdict
                    stop_loss = plan.stop_loss
                    pos_pct_at_entry = pos_pct
                    entry_cost_total = total_cost

    # Final mark-to-market / liquidate open position at final close
    final_close = float(df["Close"].iloc[-1])
    final_date = df.index[-1].strftime("%Y-%m-%d") if hasattr(df.index[-1], "strftime") else str(df.index[-1])
    if shares_held > 0:
        gross_exit = shares_held * final_close
        fee = gross_exit * fee_sell
        net_proceeds = gross_exit - fee
        pnl = net_proceeds - entry_cost_total
        ret_pct = (pnl / entry_cost_total) * 100.0 if entry_cost_total > 0 else 0.0
        cash += net_proceeds
        trades.append(
            BacktestTradeRecord(
                entry_date=entry_date,
                exit_date=final_date,
                verdict=entry_verdict,
                entry_price=round(entry_price, 2),
                exit_price=round(final_close, 2),
                stop_loss=round(stop_loss, 2),
                shares=shares_held,
                position_pct=pos_pct_at_entry,
                return_pct=round(ret_pct, 2),
                pnl=round(pnl, 2),
                exit_reason="END_OF_BACKTEST",
            )
        )
        shares_held = 0

    final_equity = cash
    daily_equities.append(final_equity)

    # Metrics
    strat_series = pd.Series(daily_equities)
    strat_rets = strat_series.pct_change().dropna()
    bars_tested = len(daily_equities)
    years = max(1 / 252, bars_tested / 252.0)

    strat_total_ret = ((final_equity - initial_capital) / initial_capital) * 100.0
    strat_cagr = (((final_equity / initial_capital) ** (1.0 / years)) - 1.0) * 100.0 if final_equity > 0 else -100.0

    strat_peak = strat_series.cummax()
    strat_dd = ((strat_series - strat_peak) / strat_peak) * 100.0
    max_dd = float(strat_dd.min())

    sharpe = (
        float((strat_rets.mean() / strat_rets.std(ddof=1)) * math.sqrt(252))
        if len(strat_rets) > 2 and float(strat_rets.std(ddof=1)) > 0
        else 0.0
    )

    if bench_aligned is not None and not pd.isna(bench_aligned.iloc[-1]) and start_bench > 0:
        bench_series = bench_aligned.iloc[warmup_bars:].dropna()
        bench_final = float(bench_series.iloc[-1])
        bench_total_ret = ((bench_final - start_bench) / start_bench) * 100.0
        bench_peak = bench_series.cummax()
        bench_max_dd = float((((bench_series - bench_peak) / bench_peak) * 100.0).min())
        bench_cagr = (((bench_final / start_bench) ** (1.0 / years)) - 1.0) * 100.0 if bench_final > 0 else -100.0
    else:
        stock_series = df["Close"].iloc[warmup_bars:].astype(float)
        bench_total_ret = ((final_close - start_close) / start_close) * 100.0
        stock_peak = stock_series.cummax()
        bench_max_dd = float((((stock_series - stock_peak) / stock_peak) * 100.0).min())
        bench_cagr = (((final_close / start_close) ** (1.0 / years)) - 1.0) * 100.0 if final_close > 0 else -100.0

    wins = [t for t in trades if t.pnl > 0]
    losses = [t for t in trades if t.pnl <= 0]
    win_rate = (len(wins) / len(trades) * 100.0) if trades else 0.0
    gross_wins = sum(t.pnl for t in wins)
    gross_losses = abs(sum(t.pnl for t in losses))
    profit_factor = round(gross_wins / gross_losses, 2) if gross_losses > 0 else (99.99 if gross_wins > 0 else 0.0)

    start_date = df.index[warmup_bars].strftime("%Y-%m-%d") if hasattr(df.index[warmup_bars], "strftime") else str(df.index[warmup_bars])
    return BacktestResponse(
        ticker=upper,
        benchmark_ticker=bench_ticker if bench_aligned is not None else upper,
        start_date=start_date,
        end_date=final_date,
        bars_tested=bars_tested,
        initial_capital=round(initial_capital, 2),
        final_equity=round(final_equity, 2),
        strategy_total_return_pct=round(strat_total_ret, 2),
        benchmark_total_return_pct=round(bench_total_ret, 2),
        excess_return_pct=round(strat_total_ret - bench_total_ret, 2),
        strategy_cagr_pct=round(strat_cagr, 2),
        benchmark_cagr_pct=round(bench_cagr, 2),
        max_drawdown_pct=round(max_dd, 2),
        benchmark_max_drawdown_pct=round(bench_max_dd, 2),
        sharpe_ratio=round(sharpe, 2),
        total_trades=len(trades),
        win_rate_pct=round(win_rate, 2),
        profit_factor=profit_factor,
        trades=trades,
        equity_curve=equity_curve,
    )
