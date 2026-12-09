export interface StockQuote {
  ticker: string
  company_name: string
  current_price: number
  previous_close: number
  change: number
  change_percent: number
  market_cap?: number
  volume?: number
  day_high?: number
  day_low?: number
  fifty_two_week_high?: number
  fifty_two_week_low?: number
  currency: string
  is_stale: boolean
  // IDX & Bloomberg domain enhancements
  is_idx?: boolean
  ara_price?: number
  arb_price?: number
  tick_size?: number
  lot_size?: number
  fifty_two_week_position?: number
  // CoinGecko domain enhancements
  sector?: string
  industry?: string
  distance_from_52w_high?: number
  distance_from_52w_low?: number
  sparkline_7d?: number[]
  change_7d_percent?: number | null
}

export interface HistoryPoint {
  timestamp: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface StockHistory {
  ticker: string
  period: string
  data: HistoryPoint[]
}

export interface StockSearchResult {
  ticker: string
  name: string
  exchange: string
  type: string
  currency?: string
  is_primary?: boolean
}

export interface FXRateItem {
  pair: string
  from_currency: string
  to_currency: string
  rate: number
  change: number
  change_percent: number
}

/** `/api/v1/fx`: USD legs and the pairs derived from them, each with status and time (D4). */
export interface FXSnapshot {
  base: string
  source: string
  as_of: string | null
  pairs: Array<{
    pair: string
    from_currency: string
    to_currency: string
    rate: number | null
    change: number | null
    change_percent: number | null
    as_of: string | null
    status: 'ok' | 'not_connected'
    reason: string | null
  }>
}

/** `/api/v1/markets`: one exchange's day (S2). Times are absolute (SGT ISO) and local "HH:MM". */
export interface TradingDay {
  date: string
  is_trading_day: boolean
  holiday: string | null
  early_close: boolean
  sessions: Array<{ name: string; start_local: string; end_local: string; start_sgt: string; end_sgt: string }>
}

export interface MarketProfile {
  code: 'US' | 'SGX' | 'IDX' | 'LSE'
  name: string
  timezone: string
  /** The market's benchmark index from the registry; null when none is recorded (LSE). */
  benchmark: { ticker: string; name: string } | null
  /** P6: yesterday's sessions, for a US session that ends after midnight SGT. */
  previous_day?: TradingDay
  today: TradingDay
  next_7_days: TradingDay[]
}

/** S3: one row of the API's instrument registry (D5): where a ticker is listed and in which currency. */
export interface Instrument {
  ticker: string
  name: string
  market: 'US' | 'SGX' | 'IDX' | 'LSE'
  currency: string
  type: 'stock' | 'etf' | 'index'
  lot_size: number | null
  tick_rule: string | null
  sector: string
  isin: string | null
  cik: string | null
}

export interface InstrumentsResponse {
  total: number
  instruments: Instrument[]
}

export interface MarketProfilesResponse {
  markets: MarketProfile[]
}

export interface FXRatesResponse {
  rates: FXRateItem[]
  as_of: string
}

export interface MarketIndex {
  name: string
  ticker: string
  current_price: number
  change: number
  change_percent: number
  is_stale: boolean
}

export interface TopMover {
  ticker: string
  company_name: string
  current_price: number
  change_percent: number
  currency?: string
}

export interface MarketSummary {
  indices: MarketIndex[]
  top_gainers: TopMover[]
  top_losers: TopMover[]
}

export interface MarketSessionInfo {
  market: string
  is_open: boolean
  session_name: string
  current_time_local: string
  timezone: string
}

export interface MarketStatusResponse {
  idx: MarketSessionInfo
  us: MarketSessionInfo
  sgx?: MarketSessionInfo
}

export interface PriceAlert {
  id: string
  ticker: string
  target_price: number
  condition: 'ABOVE' | 'BELOW'
  is_active: boolean
  created_at: string
  triggered_at?: string | null
  triggered_price?: number | null
  message?: string | null
}

export type Period = '1d' | '1w' | '1m' | '3m' | '1y'

/** P1: per-stock company data from the API (D1); `not_connected` carries the reason instead of borrowed data. */
interface CompanyDataAnswer<T> {
  ticker: string
  status: 'ok' | 'not_connected'
  source: string
  as_of: string
  reason?: string | null
  items: T[]
}

export interface CompanyQuarter {
  period_end: string
  revenue?: number | null
  net_income?: number | null
  eps_diluted?: number | null
}

export interface StockResults extends CompanyDataAnswer<CompanyQuarter> {
  /** Reporting currency of the statement; null when the source gives none. */
  currency?: string | null
  next_earnings?: string | null
  next_ex_dividend?: string | null
}

export interface StockNewsItem {
  title: string
  link: string
  source: string
  published_display?: string | null
}

export type StockNews = CompanyDataAnswer<StockNewsItem>

export interface StockFiling {
  form: string
  filed: string
  url: string
}

export type StockFilings = CompanyDataAnswer<StockFiling>
export type ChartType = 'area' | 'candle' | 'bar' | 'var'

// --- Stock Desk Institutional Technical Analysis Types ---

export interface StageInfo {
  stage_number: 0 | 1 | 2 | 3 | 4
  stage_name: string
  bias: 'BULLISH' | 'BEARISH' | 'NEUTRAL'
  confidence_pct: number
  description: string
}

export interface TradePlan {
  verdict: 'NO SIGNAL' | 'AVOID' | 'BUY ON BREAKOUT' | 'BUY ON WEAKNESS' | 'TAKE PROFIT' | 'HOLD'
  current_price: number
  buy_area_min?: number | null
  buy_area_max?: number | null
  stop_loss?: number | null
  target_1?: number | null
  target_2?: number | null
  risk_reward_ratio: string
  atr_14?: number | null
  rationale: string
}

export interface ScenarioProjection {
  name: string
  direction: 'UP' | 'DOWN' | 'SIDEWAYS'
  probability_pct: number
  evidence_score?: number
  is_calibrated_probability?: boolean
  trigger_condition: string
  price_target?: number | null
  price_target_pct?: number | null
  supporting_factors: string[]
  opposing_factors: string[]
}

export interface MarketStructure {
  trend_structure: 'LH-LL' | 'HH-HL' | 'NEUTRAL'
  trend_description: string
  nearest_support: number
  nearest_resistance: number
  drawdown_300d_pct: number
  peak_300d_price: number
  ma20: number
  ma50: number
  ma200?: number | null
  ma200_slope_pct?: number | null
  ma_stack_status: 'BEARISH_ALIGNMENT' | 'BULLISH_ALIGNMENT' | 'MIXED'
}

export interface VsaMetrics {
  up_down_volume_ratio_20d: number
  participation_status: string
  is_selling_climax: boolean
  is_stopping_volume: boolean
  is_absorption: boolean
  volume_surge_ratio: number
}

export interface MomentumMetrics {
  rsi_14: number
  rsi_status: 'OVERSOLD' | 'NEUTRAL' | 'OVERBOUGHT'
  macd_line: number
  macd_signal: number
  macd_histogram: number
  macd_bias: 'BULLISH' | 'BEARISH'
  adx_14: number
  trend_strength: 'STRONG_TREND' | 'MODERATE_TREND' | 'WEAK_RANGE'
  stoch_k: number
  stoch_d: number
  cmf_20: number
  cmf_status: 'NET_INFLOW' | 'NET_OUTFLOW' | 'NEUTRAL'
}

export interface RelativeStrengthMetrics {
  benchmark_ticker: string
  benchmark_name: string
  stock_1m_return_pct: number
  benchmark_1m_return_pct: number
  alpha_pct: number
  rating: 'OUTPERFORMING' | 'IN_LINE' | 'UNDERPERFORMING'
  kalman_beta?: number
  kalman_beta_drift?: 'BETA_EXPANDING' | 'BETA_DEFENSIVE' | 'STABLE'
  decoupling_score?: number
}

export interface WatchlistCorrelationResponse {
  tickers: string[]
  raw_correlation: number[][]
  denoised_correlation: number[][]
  lambda_plus: number
  signal_count: number
  noise_count: number
  frequency_used?: string
  is_mixed_timezone?: boolean
  interpretation: string
}

export interface BacktestTradeRecord {
  entry_date: string
  exit_date: string
  verdict: string
  entry_price: number
  exit_price: number
  stop_loss: number
  shares: number
  position_pct: number
  return_pct: number
  pnl: number
  exit_reason: string
}

export interface BacktestResponse {
  ticker: string
  benchmark_ticker: string
  start_date: string
  end_date: string
  bars_tested: number
  initial_capital: number
  final_equity: number
  strategy_total_return_pct: number
  benchmark_total_return_pct: number
  excess_return_pct: number
  strategy_cagr_pct: number
  benchmark_cagr_pct: number
  max_drawdown_pct: number
  benchmark_max_drawdown_pct: number
  sharpe_ratio: number
  total_trades: number
  win_rate_pct: number
  profit_factor: number
  trades: BacktestTradeRecord[]
  equity_curve: Array<{ date: string; strategy_equity: number; benchmark_equity: number }>
}

export interface StockDeskResponse {
  ticker: string
  company_name: string
  current_price: number
  currency: string
  as_of_date: string
  stage: StageInfo
  trade_plan: TradePlan
  scenarios: ScenarioProjection[]
  market_structure: MarketStructure
  vsa: VsaMetrics
  momentum: MomentumMetrics
  relative_strength: RelativeStrengthMetrics
  mindset_guardrail: string
}

// ==========================================
// Markets Screen Telemetry Types
// ==========================================
export interface MarketInstrument {
  ticker: string
  name: string
  category: 'INDEX' | 'ETF' | 'FX' | 'RATE' | 'COMMODITY' | string
  current_price: number
  change: number
  change_percent: number
  unit: string
  as_of: string
  source: string
  is_stale: boolean
}

export interface YieldCurvePoint {
  tenor: string
  yield_rate: number
  change_bps: number | null
  country: 'US' | 'SG' | 'ID' | string
  source: string
}

export interface UnusualMover {
  ticker: string
  name: string
  exchange: string
  current_price: number
  change_percent: number
  daily_volatility_1y: number
  z_score_shock: number
  direction: 'SURGE' | 'DUMP' | string
}

export interface MarketsOverviewResponse {
  as_of: string
  indices: MarketInstrument[]
  etfs: MarketInstrument[]
  fx_rates: MarketInstrument[]
  sovereign_rates: YieldCurvePoint[]
  commodities: MarketInstrument[]
  unusual_moves: UnusualMover[]
}

// ==========================================
// Portfolio Tracker Types
// ==========================================
export interface PortfolioHoldingItem {
  id: string
  ticker: string
  company_name: string
  exchange: string
  asset_type: string
  shares: number
  lot_size: number
  cost_basis: number
  currency: string
  purchase_date?: string | null
  sector?: string | null
  country?: string | null
  fees: number
  notes?: string | null
  /** P4: Group-model sleeve; unset means by instrument type (stock -> conviction, fund -> core). */
  sleeve?: SleeveKey | null
}

export type SleeveKey = 'core' | 'conviction' | 'trend' | 'trading_lab' | 'dry_powder'

/** P4: one Group-model sleeve, weight in the whole portfolio against its target (from /portfolio/analyze). */
export interface PortfolioSleeve {
  key: SleeveKey
  name: string
  target_percent: number
  weight_percent: number
  gap_points: number
  rebalance: boolean
  tickers: string[]
}

/** P4: today's holdings and the benchmark over the last year, indexed to 100. */
export interface PerformancePoint {
  date: string
  portfolio: number
  benchmark?: number | null
}

export interface HoldingPerformance {
  holding: PortfolioHoldingItem
  current_price: number
  current_value_native: number
  current_value_base: number
  cost_value_base: number
  fees_base?: number
  unrealized_pnl_base: number
  unrealized_pnl_percent: number
  weight_percent: number
  stock_return_pct: number
  fx_return_pct: number
  stock_alpha_contribution_base: number
  fx_contribution_base: number
  is_above_8pct_cap: boolean
  is_above_12pct_trim: boolean
}

export interface PortfolioAllocationBreakdown {
  by_sector: Record<string, number>
  by_country: Record<string, number>
  by_currency: Record<string, number>
}

export interface PortfolioRiskMetrics {
  portfolio_beta: number | null
  annualized_volatility: number | null
  max_drawdown: number | null
  sharpe_ratio: number | null
  position_cap_warnings: string[]
}

export interface PortfolioAnalysisResponse {
  base_currency: string
  as_of: string
  total_cost_base: number
  total_value_base: number
  total_fees_base?: number
  unrealized_pnl_base: number
  unrealized_pnl_percent: number
  total_stock_move_pnl_base: number
  total_fx_move_pnl_base: number
  total_stock_move_pnl_percent?: number
  total_fx_move_pnl_percent?: number
  holdings: HoldingPerformance[]
  allocation: PortfolioAllocationBreakdown
  risk: PortfolioRiskMetrics
  benchmark_comparison: Record<string, number | null>
  market?: string | null
  market_value_base?: number | null
  market_weight_percent?: number | null
  cost_fx_note?: string | null
  sleeves?: PortfolioSleeve[]
  performance?: PerformancePoint[]
  performance_benchmark?: string | null
}

export interface AuthUserProfile {
  id: string
  email: string
  display_name?: string | null
  created_at: string
  role?: UserRole
}

export type UserRole = 'user' | 'admin'

export interface AuthTokenResponse {
  access_token: string
  token_type: string
  user: AuthUserProfile
}

export interface WatchlistStateResponse {
  owner_id: string
  tickers: string[]
  items: Array<{ ticker: string; added_at: string }>
}

export interface CentralBankRow {
  market: 'US' | 'SGX' | 'IDX'
  bank: string
  indicator: string
  value_pct: number | null
  as_of: string | null
  source: string | null
  status: 'connected' | 'manual' | 'not_connected'
  reason?: string | null
}

export interface TreasuryPoint {
  tenor: string
  yield_pct: number | null
  yield_1m_ago_pct: number | null
  change_1m_bps: number | null
}

export interface TreasuryCurve {
  source: string
  /** The date of the data, not the date it was fetched. */
  as_of_date: string | null
  curve: TreasuryPoint[]
  spread_10y_2y: number | null
}

export interface MasSora {
  sora_pct: number | null
  as_of: string | null
  source: string
  reason?: string | null
}

export interface CpiRow {
  country: string
  label: string
  cpi_pct: number
  period: string
  source: string
}

/** An FX card, taken from the FX service with its source and time. */
export interface MacroFxRow {
  pair: string
  rate: number | null
  change_percent: number | null
  as_of: string | null
  source: string
  status: 'ok' | 'not_connected'
  reason?: string | null
}

export interface CommodityRow {
  ticker: string
  name: string
  name_id: string
  unit: string
  price: number | null
  change_percent: number | null
  as_of: string | null
  source: string
  status: 'ok' | 'not_connected'
  reason?: string | null
}

export interface MacroIntelligenceResponse {
  as_of: string
  market: 'GLOBAL' | 'US' | 'SGX' | 'IDX'
  central_banks: CentralBankRow[]
  treasury: TreasuryCurve | null
  mas: MasSora | null
  inflation: CpiRow[]
  fx: MacroFxRow[]
  commodities: CommodityRow[]
}

export interface NewsArticle {
  title: string
  link: string
  source: string
  published_at: string | null
  published_display: string
  tags: string[]
  market: 'US' | 'SGX' | 'IDX'
}

/** A feed that did not answer, named so the page can say which headlines are missing. */
export interface UnavailableFeed {
  source: string
  market: 'US' | 'SGX' | 'IDX'
  reason: string
}

export interface NewsFeedResponse {
  as_of: string
  lens: string
  market: 'GLOBAL' | 'US' | 'SGX' | 'IDX'
  count: number
  articles: NewsArticle[]
  unavailable_feeds: UnavailableFeed[]
}

/** One calendar row; every event names its source (Yahoo Finance, a central bank, an exchange holiday list). */
export interface CalendarEvent {
  date_iso: string
  datetime_iso?: string | null
  date_label: string
  days_away: number
  market: 'US' | 'SGX' | 'IDX'
  type: 'EARNINGS' | 'DIVIDEND' | 'MACRO' | 'HOLIDAY'
  ticker: string | null
  event: string
  status: 'CONFIRMED' | 'EST.'
  source: string
  source_url?: string | null
}

export interface QuarterTracker {
  quarter_label: string
  day_of_quarter: number
  total_days: number
  days_left: number
  progress_pct: number
}

export interface CalendarEventsResponse {
  as_of: string
  market: 'GLOBAL' | 'US' | 'SGX' | 'IDX'
  quarter_tracker: QuarterTracker
  events: CalendarEvent[]
}

export interface ModelsOverviewResponse {
  as_of: string
  base_currency: string
  total_value_base: number | null
  portfolio_status?: { status: 'ok' | 'not_connected'; reason: string | null }
  trend_signals: Array<{
    ticker: string
    asset: string
    month_end: number | null
    sma_10m: number | null
    distance_pct: number | null
    signal: 'HOLD' | 'CASH' | 'UNAVAILABLE'
  }>
  concentration: {
    top3_pct: number
    top3_tickers: string[]
    largest_ticker: string | null
    largest_pct: number
    by_currency: Record<string, number>
  } | null
  stress_tests: Array<{
    scenario: string
    market?: 'US' | 'SGX' | 'IDX'
    hits: string
    portfolio_pct: number
    impact_base: number
  }>
}

export interface TriggeredAlertEvent {
  alert_id: string
  ticker: string
  condition: 'ABOVE' | 'BELOW'
  target_price: number
  current_price: number
  triggered_at: string
  message: string
}




// ---------------------------------------------------------------------------
// Market layers (GLOBAL · US · SGX · IDX)
// ---------------------------------------------------------------------------
export type MarketCode = 'US' | 'SGX' | 'IDX'
export type MarketParamCode = 'GLOBAL' | MarketCode

export interface LayerStockRow {
  ticker: string
  name: string
  market: MarketCode
  sector: string
  currency: string
  price: number
  change_percent: number
  volume?: number | null
  market_cap?: number | null
  distance_from_52w_high?: number | null
  fifty_two_week_position?: number | null
}

export interface MoversResponse {
  market: MarketParamCode
  as_of: string
  universe_size: number
  gainers: LayerStockRow[]
  losers: LayerStockRow[]
  most_active: LayerStockRow[]
}

export interface SectorRow {
  sector: string
  avg_change_percent: number | null
  count: number
  best?: string | null
  worst?: string | null
  by_market: Partial<Record<MarketCode, number>>
}

export interface SectorsResponse {
  market: MarketParamCode
  as_of: string
  sectors: SectorRow[]
}

export interface ScreenerResponse {
  market: MarketParamCode
  as_of: string
  universe_size: number
  filters: Record<string, number | string | null>
  rows: LayerStockRow[]
}
