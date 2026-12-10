from typing import Annotated, Literal

from pydantic import BaseModel, Field

# SEC5: limits on what one caller can send or store. Each ticker costs a request to Yahoo, which blocks the
# server's address (for every visitor) when one request asks for hundreds.
MAX_HOLDINGS = 200
MAX_ACTIVE_ALERTS = 100
TickerText = Annotated[str, Field(max_length=20)]


class StockQuoteResponse(BaseModel):
    ticker: str = Field(..., examples=["AAPL"])
    company_name: str = Field(..., examples=["Apple Inc."])
    current_price: float = Field(..., examples=[150.25])
    previous_close: float = Field(..., examples=[148.0])
    change: float = Field(..., examples=[2.25])
    change_percent: float = Field(..., examples=[1.52])
    market_cap: float | None = None
    volume: int | None = None
    day_high: float | None = None
    day_low: float | None = None
    fifty_two_week_high: float | None = None
    fifty_two_week_low: float | None = None
    currency: str = "USD"
    is_stale: bool = False
    # IDX & Bloomberg Domain Enhancements
    is_idx: bool = False
    ara_price: float | None = None
    arb_price: float | None = None
    tick_size: float | None = None  # B2: registry tick rule (SGX ticks are below 1)
    lot_size: int = 100
    fifty_two_week_position: float | None = None
    # CoinGecko Enhancements
    sector: str | None = None
    industry: str | None = None
    distance_from_52w_high: float | None = None
    distance_from_52w_low: float | None = None
    sparkline_7d: list[float] = Field(default_factory=list)
    change_7d_percent: float | None = None  # B1: from daily closes; None when history is missing
    # D6 provenance: where the price came from, when it was set, and whether it is live, delayed or a close
    source: str | None = None
    as_of: str | None = None
    feed_type: Literal["live", "delayed", "close"] | None = None
    delay_minutes: int | None = None


class HistoryPoint(BaseModel):
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: int


class StockHistoryResponse(BaseModel):
    ticker: str
    period: str
    data: list[HistoryPoint]


class StockSearchResult(BaseModel):
    ticker: str
    name: str
    exchange: str
    type: str = "EQUITY"
    currency: str = "USD"
    is_primary: bool = True


class FXRateItem(BaseModel):
    pair: str  # e.g. "USD/SGD", "USD/IDR", "USD/JPY", "SGD/IDR"
    from_currency: str
    to_currency: str
    rate: float
    change: float = 0.0
    change_percent: float = 0.0


class FXRatesResponse(BaseModel):
    rates: list[FXRateItem]
    as_of: str


class MarketIndex(BaseModel):
    name: str
    ticker: str
    current_price: float
    change: float
    change_percent: float
    is_stale: bool = False


class TopMover(BaseModel):
    ticker: str
    company_name: str
    current_price: float
    change_percent: float
    currency: str = "USD"


class MarketSummaryResponse(BaseModel):
    indices: list[MarketIndex]
    top_gainers: list[TopMover]
    top_losers: list[TopMover]


class MarketSessionInfo(BaseModel):
    market: str
    is_open: bool
    session_name: str
    current_time_local: str
    timezone: str


class MarketStatusResponse(BaseModel):
    idx: MarketSessionInfo
    us: MarketSessionInfo
    sgx: MarketSessionInfo | None = None


class WatchlistAddRequest(BaseModel):
    ticker: str = Field(..., max_length=10, examples=["MSFT"])


class WatchlistItem(BaseModel):
    ticker: str
    added_at: str


class BatchQuoteRequest(BaseModel):
    tickers: list[str] = Field(..., max_length=60)


class PriceAlertCreate(BaseModel):
    ticker: str = Field(..., max_length=10, examples=["BBCA.JK"])
    target_price: float = Field(..., gt=0, examples=[6200.0])
    condition: str = Field("ABOVE", pattern="^(ABOVE|BELOW)$")


class PriceAlertResponse(BaseModel):
    id: str
    ticker: str
    target_price: float
    condition: str
    is_active: bool = True
    created_at: str
    triggered_at: str | None = None
    triggered_price: float | None = None
    message: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str


# --- Stock Desk Institutional Technical Analysis Schemas ---


class StageInfo(BaseModel):
    stage_number: int = Field(
        ...,
        ge=0,
        le=4,
        description="Weinstein Stage: 0=Unclear/No Signal, 1=Base, 2=Markup, 3=Distribution, 4=Markdown",
    )
    stage_name: str = Field(..., examples=["Stage 4 - Markdown / Downtrend"])
    bias: str = Field(..., examples=["BEARISH", "BULLISH", "NEUTRAL"])
    confidence_pct: int = Field(..., ge=0, le=100, examples=[85])
    description: str


class TradePlan(BaseModel):
    verdict: str = Field(
        ...,
        examples=["NO SIGNAL", "AVOID", "BUY ON BREAKOUT", "BUY ON WEAKNESS", "TAKE PROFIT", "HOLD"],
    )
    current_price: float
    buy_area_min: float | None = None
    buy_area_max: float | None = None
    stop_loss: float | None = None
    target_1: float | None = None
    target_2: float | None = None
    risk_reward_ratio: str = Field(..., examples=["1:2.5", "N/A"])
    atr_14: float | None = None
    rationale: str


class ScenarioProjection(BaseModel):
    name: str = Field(..., examples=["Bullish Rebound", "Bearish Continuation", "Base Consolidation"])
    direction: str = Field(..., examples=["UP", "DOWN", "SIDEWAYS"])
    probability_pct: int = Field(..., ge=0, le=100, description="Legacy alias for evidence_score (not a calibrated probability)")
    evidence_score: int = Field(default=0, ge=0, le=100, description="Unweighted multi-pillar evidence score (0-100)")
    is_calibrated_probability: bool = False
    trigger_condition: str
    price_target: float | None = None
    price_target_pct: float | None = None
    supporting_factors: list[str] = Field(default_factory=list)
    opposing_factors: list[str] = Field(default_factory=list)


class MarketStructure(BaseModel):
    trend_structure: str = Field(..., examples=["LH-LL", "HH-HL", "NEUTRAL"])
    trend_description: str
    nearest_support: float
    nearest_resistance: float
    drawdown_300d_pct: float
    peak_300d_price: float
    ma20: float
    ma50: float
    ma200: float | None = None
    ma200_slope_pct: float | None = None
    ma_stack_status: str = Field(..., examples=["BEARISH_ALIGNMENT", "BULLISH_ALIGNMENT", "MIXED"])


class VsaMetrics(BaseModel):
    up_down_volume_ratio_20d: float
    participation_status: str = Field(..., examples=["Dominant Selling Pressure", "Dominant Buying Pressure", "Balanced Participation"])
    is_selling_climax: bool = False
    is_stopping_volume: bool = False
    is_absorption: bool = False
    volume_surge_ratio: float


class MomentumMetrics(BaseModel):
    rsi_14: float
    rsi_status: str = Field(..., examples=["OVERSOLD", "NEUTRAL", "OVERBOUGHT"])
    macd_line: float
    macd_signal: float
    macd_histogram: float
    macd_bias: str = Field(..., examples=["BULLISH", "BEARISH"])
    adx_14: float
    trend_strength: str = Field(..., examples=["STRONG_TREND", "MODERATE_TREND", "WEAK_RANGE"])
    stoch_k: float
    stoch_d: float
    cmf_20: float
    cmf_status: str = Field(..., examples=["NET_INFLOW", "NET_OUTFLOW", "NEUTRAL"])


class RelativeStrengthMetrics(BaseModel):
    benchmark_ticker: str = Field(..., examples=["^JKSE", "^GSPC"])
    benchmark_name: str = Field(..., examples=["IHSG", "S&P 500"])
    stock_1m_return_pct: float
    benchmark_1m_return_pct: float
    alpha_pct: float
    rating: str = Field(..., examples=["OUTPERFORMING", "IN_LINE", "UNDERPERFORMING"])
    kalman_beta: float = Field(default=1.0, description="Dynamic beta estimated via 1D state-space Kalman Filter")
    kalman_beta_drift: str = Field(default="STABLE", description="BETA_EXPANDING, BETA_DEFENSIVE, or STABLE")
    decoupling_score: float = Field(default=0.0, description="Idiosyncratic decoupling index from benchmark (0-100%)")


class WatchlistCorrelationRequest(BaseModel):
    tickers: list[TickerText] = Field(default_factory=list, max_length=100, description="List of ticker symbols to correlate (max 16)")
    frequency: str = Field(default="auto", pattern="^(auto|daily|weekly)$", description="Return frequency: auto uses weekly when mixing market timezones")


class WatchlistCorrelationResponse(BaseModel):
    tickers: list[str]
    raw_correlation: list[list[float]]
    denoised_correlation: list[list[float]]
    lambda_plus: float
    signal_count: int
    noise_count: int
    frequency_used: str = "daily"
    is_mixed_timezone: bool = False
    interpretation: str


class AnalysisDeskResponse(BaseModel):
    ticker: str
    company_name: str
    current_price: float
    currency: str = "USD"
    as_of_date: str
    stage: StageInfo
    trade_plan: TradePlan
    scenarios: list[ScenarioProjection]
    market_structure: MarketStructure
    vsa: VsaMetrics
    momentum: MomentumMetrics
    relative_strength: RelativeStrengthMetrics
    mindset_guardrail: str


class SecurityMasterItem(BaseModel):
    ticker: str
    name: str
    exchange: str
    currency: str
    asset_type: str = "EQUITY"
    sector: str | None = None
    industry: str | None = None
    isin: str | None = None
    cik: str | None = None
    is_primary: bool = True
    is_active: bool = True


class SecurityMasterResponse(BaseModel):
    total: int
    securities: list[SecurityMasterItem]
    as_of: str


# ==========================================
# Markets Screen Telemetry Models
# ==========================================
class MarketInstrument(BaseModel):
    ticker: str
    name: str
    category: str  # 'INDEX' | 'ETF' | 'FX' | 'RATE' | 'COMMODITY'
    current_price: float
    change: float
    change_percent: float
    unit: str = "$"
    as_of: str
    source: str
    is_stale: bool = False


class YieldCurvePoint(BaseModel):
    tenor: str  # '3M', '6M', '2Y', '5Y', '10Y', '30Y'
    yield_rate: float  # in percentage, e.g. 4.25
    change_bps: float | None = None  # basis points change; the source names the period
    country: str  # 'US', 'SG', 'ID'
    source: str = "Central Bank / Treasury"


class UnusualMover(BaseModel):
    ticker: str
    name: str
    exchange: str
    current_price: float
    change_percent: float
    daily_volatility_1y: float
    z_score_shock: float  # daily return / 1y daily vol
    direction: str  # 'SURGE' | 'DUMP'


class MarketsOverviewResponse(BaseModel):
    as_of: str
    indices: list[MarketInstrument]
    etfs: list[MarketInstrument]
    fx_rates: list[MarketInstrument]
    sovereign_rates: list[YieldCurvePoint]
    commodities: list[MarketInstrument]
    unusual_moves: list[UnusualMover]


# ==========================================
# Portfolio Tracker Models
# ==========================================
SleeveKey = Literal["core", "conviction", "trend", "trading_lab", "dry_powder"]


class PortfolioHoldingItem(BaseModel):
    id: str = Field(max_length=64)
    ticker: TickerText
    company_name: str = Field(max_length=200)
    exchange: str = Field(max_length=20)  # 'US' | 'SGX' | 'IDX' | 'LSE'
    asset_type: str = Field(default="EQUITY", max_length=20)
    shares: float
    lot_size: int = 1
    cost_basis: float
    currency: str = Field(max_length=10)  # 'USD' | 'SGD' | 'IDR' | 'GBP'
    purchase_date: str | None = Field(default=None, max_length=40)
    sector: str | None = Field(default=None, max_length=80)
    country: str | None = Field(default=None, max_length=40)  # 'US', 'SG', 'ID', 'IE' (Ireland UCITS)
    fees: float = 0.0
    notes: str | None = Field(default=None, max_length=1000)
    # P4: the Group-model sleeve this holding is placed in; None means by instrument type (stock -> conviction)
    sleeve: SleeveKey | None = None


class HoldingPerformance(BaseModel):
    holding: PortfolioHoldingItem
    current_price: float
    current_value_native: float
    current_value_base: float
    cost_value_base: float
    fees_base: float = 0.0
    unrealized_pnl_base: float
    unrealized_pnl_percent: float
    weight_percent: float
    stock_return_pct: float
    fx_return_pct: float
    stock_alpha_contribution_base: float
    fx_contribution_base: float
    is_above_8pct_cap: bool
    is_above_12pct_trim: bool


class PortfolioAllocationBreakdown(BaseModel):
    by_sector: dict[str, float]
    by_country: dict[str, float]
    by_currency: dict[str, float]


class PortfolioRiskMetrics(BaseModel):
    # B4: from a year of daily closes (listing currency); None when any holding has no history
    portfolio_beta: float | None = None
    annualized_volatility: float | None = None
    max_drawdown: float | None = None
    sharpe_ratio: float | None = None
    position_cap_warnings: list[str]


class PortfolioSleeve(BaseModel):
    """P4: one Group-model sleeve: its weight in the whole portfolio against its target."""

    key: SleeveKey
    name: str
    target_percent: float
    weight_percent: float
    gap_points: float
    rebalance: bool
    tickers: list[str]


class PerformancePoint(BaseModel):
    """P4: today's holdings and the benchmark over the last year, both indexed to 100 at the first date."""

    date: str
    portfolio: float
    benchmark: float | None = None


class PortfolioAnalysisResponse(BaseModel):
    base_currency: str = "USD"
    as_of: str
    total_cost_base: float
    total_value_base: float
    total_fees_base: float = 0.0
    unrealized_pnl_base: float
    unrealized_pnl_percent: float
    total_stock_move_pnl_base: float
    total_fx_move_pnl_base: float
    # P4: the stock and FX moves as a percent of cost, worked out here rather than in the browser
    total_stock_move_pnl_percent: float = 0.0
    total_fx_move_pnl_percent: float = 0.0
    holdings: list[HoldingPerformance]
    allocation: PortfolioAllocationBreakdown
    risk: PortfolioRiskMetrics
    benchmark_comparison: dict[str, float | None]
    # B6: when a market filter is set, `holdings` is that market's slice; weights and totals stay whole-portfolio
    market: str | None = None
    market_value_base: float | None = None
    market_weight_percent: float | None = None
    # Holdings whose cost had no FX close for the purchase date (converted at today's rate instead)
    cost_fx_note: str | None = None
    # P4: Group-model sleeves (whole portfolio) and the 1-year line of today's holdings against VWRA
    sleeves: list[PortfolioSleeve] = []
    performance: list[PerformancePoint] = []
    performance_benchmark: str | None = None


class PortfolioAnalyzeRequest(BaseModel):
    base_currency: str = Field(default="USD", max_length=10)
    holdings: list[PortfolioHoldingItem] = Field(max_length=MAX_HOLDINGS)
    # B6: send the whole portfolio; the market only filters which holdings come back
    market: Literal["US", "SGX", "IDX"] | None = None


class BacktestTradeRecord(BaseModel):
    entry_date: str
    exit_date: str
    verdict: str
    entry_price: float
    exit_price: float
    stop_loss: float
    shares: int
    position_pct: float
    return_pct: float
    pnl: float
    exit_reason: str


class BacktestResponse(BaseModel):
    ticker: str
    benchmark_ticker: str
    start_date: str
    end_date: str
    bars_tested: int
    initial_capital: float
    final_equity: float
    strategy_total_return_pct: float
    benchmark_total_return_pct: float
    excess_return_pct: float
    strategy_cagr_pct: float
    benchmark_cagr_pct: float
    max_drawdown_pct: float
    benchmark_max_drawdown_pct: float
    sharpe_ratio: float
    total_trades: int
    win_rate_pct: float
    profit_factor: float
    trades: list[BacktestTradeRecord] = Field(default_factory=list)
    equity_curve: list[dict[str, float | str]] = Field(default_factory=list)


# ==========================================
# Auth, Cloud Sync & Paper Trading Models
# ==========================================
class AuthRegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    display_name: str | None = Field(default=None, max_length=80)
    workspace_id: str | None = Field(default=None, max_length=64)


class AuthLoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)
    workspace_id: str | None = Field(default=None, max_length=64)


class AdminLoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)
    otp: str = Field(..., pattern=r"^\d{6}$")


class AuthUserProfile(BaseModel):
    id: str
    email: str
    display_name: str | None = None
    created_at: str
    role: Literal["user", "admin"] = "user"


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthUserProfile


class WatchlistSyncRequest(BaseModel):
    tickers: list[TickerText] = Field(default_factory=list, max_length=100)


class WatchlistStateResponse(BaseModel):
    owner_id: str
    tickers: list[str]
    items: list[WatchlistItem] = Field(default_factory=list)


class PortfolioHoldingsReplaceRequest(BaseModel):
    holdings: list[PortfolioHoldingItem] = Field(default_factory=list, max_length=MAX_HOLDINGS)





# ==========================================================
# Market layers (GLOBAL · US · SGX · IDX)
# ==========================================================
class LayerStockRow(BaseModel):
    ticker: str
    name: str
    market: Literal["US", "SGX", "IDX"]
    sector: str
    currency: str
    price: float
    change_percent: float
    volume: int | None = None
    market_cap: float | None = None
    distance_from_52w_high: float | None = None
    fifty_two_week_position: float | None = None


class TreasuryPoint(BaseModel):
    tenor: str
    yield_pct: float | None = None
    yield_1m_ago_pct: float | None = None
    change_1m_bps: float | None = None


class TreasuryCurve(BaseModel):
    source: str
    as_of_date: str | None = None  # the date of the data
    curve: list[TreasuryPoint]
    spread_10y_2y: float | None = None


class MasSora(BaseModel):
    sora_pct: float | None = None
    as_of: str | None = None
    source: str
    reason: str | None = None


class CpiRow(BaseModel):
    country: str
    label: str
    cpi_pct: float
    period: str
    source: str


class CentralBankRow(BaseModel):
    market: Literal["US", "SGX", "IDX"]
    bank: str
    indicator: str
    value_pct: float | None = None
    as_of: str | None = None
    source: str | None = None
    status: Literal["connected", "manual", "not_connected"]
    reason: str | None = None


class MacroFxRow(BaseModel):
    pair: str
    rate: float | None = None
    change_percent: float | None = None
    as_of: str | None = None
    source: str
    status: Literal["ok", "not_connected"]
    reason: str | None = None


class CommodityRow(BaseModel):
    ticker: str
    name: str
    name_id: str
    unit: str
    price: float | None = None
    change_percent: float | None = None
    as_of: str | None = None
    source: str
    status: Literal["ok", "not_connected"]
    reason: str | None = None


class MacroResponse(BaseModel):
    as_of: str
    market: Literal["GLOBAL", "US", "SGX", "IDX"]
    treasury: TreasuryCurve | None = None
    mas: MasSora | None = None
    inflation: list[CpiRow]
    central_banks: list[CentralBankRow]
    fx: list[MacroFxRow]  # from the FX service, with its source and time
    commodities: list[CommodityRow]


class NewsArticle(BaseModel):
    title: str
    link: str
    source: str
    published_at: str | None = None  # None when the feed gave no date; no time is made up
    published_display: str
    tags: list[str]
    market: Literal["US", "SGX", "IDX"]


class UnavailableFeed(BaseModel):
    source: str
    market: Literal["US", "SGX", "IDX"]
    reason: str


class NewsFeedResponse(BaseModel):
    as_of: str
    lens: str
    market: Literal["GLOBAL", "US", "SGX", "IDX"]
    count: int
    articles: list[NewsArticle]
    unavailable_feeds: list[UnavailableFeed]  # feeds that did not answer, so the page can say which


class CalendarEvent(BaseModel):
    date_iso: str
    datetime_iso: str | None = None
    date_label: str
    days_away: int
    market: Literal["US", "SGX", "IDX"]
    type: Literal["EARNINGS", "DIVIDEND", "MACRO", "HOLIDAY"]
    ticker: str | None = None
    event: str
    status: Literal["CONFIRMED", "EST."]
    source: str  # every event names where it came from
    source_url: str | None = None


class QuarterTracker(BaseModel):
    quarter_label: str
    day_of_quarter: int
    total_days: int
    days_left: int
    progress_pct: int


class CalendarEventsResponse(BaseModel):
    as_of: str
    market: Literal["GLOBAL", "US", "SGX", "IDX"]
    quarter_tracker: QuarterTracker
    events: list[CalendarEvent]


class MoversResponse(BaseModel):
    market: Literal["GLOBAL", "US", "SGX", "IDX"]
    as_of: str
    universe_size: int
    gainers: list[LayerStockRow]
    losers: list[LayerStockRow]
    most_active: list[LayerStockRow]


class SectorRow(BaseModel):
    sector: str
    avg_change_percent: float | None  # B7: market-cap weighted; None when no member has a cap
    count: int
    best: str | None = None
    worst: str | None = None
    by_market: dict[str, float] = Field(default_factory=dict)


class SectorsResponse(BaseModel):
    market: Literal["GLOBAL", "US", "SGX", "IDX"]
    as_of: str
    sectors: list[SectorRow]


class ScreenerResponse(BaseModel):
    market: Literal["GLOBAL", "US", "SGX", "IDX"]
    as_of: str
    universe_size: int
    filters: dict[str, float | str | None]
    rows: list[LayerStockRow]


class CompanyQuarter(BaseModel):
    period_end: str
    revenue: float | None = None
    net_income: float | None = None
    eps_diluted: float | None = None


class StockResultsResponse(BaseModel):
    """Last four quarters and the next earnings and ex-dividend dates, or not_connected with the reason (D1, P1)."""

    ticker: str
    status: Literal["ok", "not_connected"]
    source: str
    as_of: str
    reason: str | None = None
    items: list[CompanyQuarter]
    currency: str | None = None
    next_earnings: str | None = None
    next_ex_dividend: str | None = None


class StockNewsItem(BaseModel):
    title: str
    link: str
    source: str
    published_at: str | None = None
    published_display: str | None = None


class StockNewsResponse(BaseModel):
    ticker: str
    status: Literal["ok", "not_connected"]
    source: str
    as_of: str
    reason: str | None = None
    items: list[StockNewsItem]


class StockFiling(BaseModel):
    form: str
    filed: str
    period: str | None = None
    url: str


class StockFilingsResponse(BaseModel):
    ticker: str
    status: Literal["ok", "not_connected"]
    source: str
    as_of: str
    reason: str | None = None
    items: list[StockFiling]
