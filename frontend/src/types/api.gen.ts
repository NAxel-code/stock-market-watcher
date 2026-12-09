// Generated from the FastAPI OpenAPI schema by backend/scripts/gen_api_types.py. Do not edit.

export interface AdminLoginRequest {
  email: string
  password: string
  otp: string
}

export interface AnalysisDeskResponse {
  ticker: string
  company_name: string
  current_price: number
  currency?: string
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

export interface AuthLoginRequest {
  email: string
  password: string
  workspace_id?: string | null
}

export interface AuthRegisterRequest {
  email: string
  password: string
  display_name?: string | null
  workspace_id?: string | null
}

export interface AuthTokenResponse {
  access_token: string
  token_type?: string
  user: AuthUserProfile
}

export interface AuthUserProfile {
  id: string
  email: string
  display_name?: string | null
  created_at: string
  role?: "user" | "admin"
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
  trades?: BacktestTradeRecord[]
  equity_curve?: (Record<string, number | string>)[]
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

export interface CalendarEvent {
  date_iso: string
  datetime_iso?: string | null
  date_label: string
  days_away: number
  market: "US" | "SGX" | "IDX"
  type: "EARNINGS" | "DIVIDEND" | "MACRO" | "HOLIDAY"
  ticker?: string | null
  event: string
  status: "CONFIRMED" | "EST."
  source: string
  source_url?: string | null
}

export interface CalendarEventsResponse {
  as_of: string
  market: "GLOBAL" | "US" | "SGX" | "IDX"
  quarter_tracker: QuarterTracker
  events: CalendarEvent[]
}

export interface CentralBankRow {
  market: "US" | "SGX" | "IDX"
  bank: string
  indicator: string
  value_pct?: number | null
  as_of?: string | null
  source?: string | null
  status: "connected" | "manual" | "not_connected"
  reason?: string | null
}

export interface CommodityRow {
  ticker: string
  name: string
  name_id: string
  unit: string
  price?: number | null
  change_percent?: number | null
  as_of?: string | null
  source: string
  status: "ok" | "not_connected"
  reason?: string | null
}

export interface CompanyQuarter {
  period_end: string
  revenue?: number | null
  net_income?: number | null
  eps_diluted?: number | null
}

export interface CpiRow {
  country: string
  label: string
  cpi_pct: number
  period: string
  source: string
}

export interface FXRateItem {
  pair: string
  from_currency: string
  to_currency: string
  rate: number
  change?: number
  change_percent?: number
}

export interface FXRatesResponse {
  rates: FXRateItem[]
  as_of: string
}

export interface HTTPValidationError {
  detail?: ValidationError[]
}

export interface HealthResponse {
  status: string
  service: string
}

export interface HistoryPoint {
  timestamp: string
  open: number
  high: number
  low: number
  close: number
  volume: number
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

export interface LayerStockRow {
  ticker: string
  name: string
  market: "US" | "SGX" | "IDX"
  sector: string
  currency: string
  price: number
  change_percent: number
  volume?: number | null
  market_cap?: number | null
  distance_from_52w_high?: number | null
  fifty_two_week_position?: number | null
}

export interface MacroFxRow {
  pair: string
  rate?: number | null
  change_percent?: number | null
  as_of?: string | null
  source: string
  status: "ok" | "not_connected"
  reason?: string | null
}

export interface MacroResponse {
  as_of: string
  market: "GLOBAL" | "US" | "SGX" | "IDX"
  treasury?: TreasuryCurve | null
  mas?: MasSora | null
  inflation: CpiRow[]
  central_banks: CentralBankRow[]
  fx: MacroFxRow[]
  commodities: CommodityRow[]
}

export interface MarketIndex {
  name: string
  ticker: string
  current_price: number
  change: number
  change_percent: number
  is_stale?: boolean
}

export interface MarketInstrument {
  ticker: string
  name: string
  category: string
  current_price: number
  change: number
  change_percent: number
  unit?: string
  as_of: string
  source: string
  is_stale?: boolean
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
  sgx?: MarketSessionInfo | null
}

export interface MarketStructure {
  trend_structure: string
  trend_description: string
  nearest_support: number
  nearest_resistance: number
  drawdown_300d_pct: number
  peak_300d_price: number
  ma20: number
  ma50: number
  ma200?: number | null
  ma200_slope_pct?: number | null
  ma_stack_status: string
}

export interface MarketSummaryResponse {
  indices: MarketIndex[]
  top_gainers: TopMover[]
  top_losers: TopMover[]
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

export interface MasSora {
  sora_pct?: number | null
  as_of?: string | null
  source: string
  reason?: string | null
}

export interface MomentumMetrics {
  rsi_14: number
  rsi_status: string
  macd_line: number
  macd_signal: number
  macd_histogram: number
  macd_bias: string
  adx_14: number
  trend_strength: string
  stoch_k: number
  stoch_d: number
  cmf_20: number
  cmf_status: string
}

export interface MoversResponse {
  market: "GLOBAL" | "US" | "SGX" | "IDX"
  as_of: string
  universe_size: number
  gainers: LayerStockRow[]
  losers: LayerStockRow[]
  most_active: LayerStockRow[]
}

export interface NewsArticle {
  title: string
  link: string
  source: string
  published_at?: string | null
  published_display: string
  tags: string[]
  market: "US" | "SGX" | "IDX"
}

export interface NewsFeedResponse {
  as_of: string
  lens: string
  market: "GLOBAL" | "US" | "SGX" | "IDX"
  count: number
  articles: NewsArticle[]
  unavailable_feeds: UnavailableFeed[]
}

export interface PerformancePoint {
  date: string
  portfolio: number
  benchmark?: number | null
}

export interface PortfolioAllocationBreakdown {
  by_sector: Record<string, number>
  by_country: Record<string, number>
  by_currency: Record<string, number>
}

export interface PortfolioAnalysisResponse {
  base_currency?: string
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

export interface PortfolioAnalyzeRequest {
  base_currency?: string
  holdings: PortfolioHoldingItem[]
  market?: "US" | "SGX" | "IDX" | null
}

export interface PortfolioHoldingItem {
  id: string
  ticker: string
  company_name: string
  exchange: string
  asset_type?: string
  shares: number
  lot_size?: number
  cost_basis: number
  currency: string
  purchase_date?: string | null
  sector?: string | null
  country?: string | null
  fees?: number
  notes?: string | null
  sleeve?: "core" | "conviction" | "trend" | "trading_lab" | "dry_powder" | null
}

export interface PortfolioHoldingsReplaceRequest {
  holdings?: PortfolioHoldingItem[]
}

export interface PortfolioRiskMetrics {
  portfolio_beta?: number | null
  annualized_volatility?: number | null
  max_drawdown?: number | null
  sharpe_ratio?: number | null
  position_cap_warnings: string[]
}

export interface PortfolioSleeve {
  key: "core" | "conviction" | "trend" | "trading_lab" | "dry_powder"
  name: string
  target_percent: number
  weight_percent: number
  gap_points: number
  rebalance: boolean
  tickers: string[]
}

export interface PriceAlertCreate {
  ticker: string
  target_price: number
  condition?: string
}

export interface PriceAlertResponse {
  id: string
  ticker: string
  target_price: number
  condition: string
  is_active?: boolean
  created_at: string
  triggered_at?: string | null
  triggered_price?: number | null
  message?: string | null
}

export interface QuarterTracker {
  quarter_label: string
  day_of_quarter: number
  total_days: number
  days_left: number
  progress_pct: number
}

export interface RelativeStrengthMetrics {
  benchmark_ticker: string
  benchmark_name: string
  stock_1m_return_pct: number
  benchmark_1m_return_pct: number
  alpha_pct: number
  rating: string
  kalman_beta?: number
  kalman_beta_drift?: string
  decoupling_score?: number
}

export interface ScenarioProjection {
  name: string
  direction: string
  probability_pct: number
  evidence_score?: number
  is_calibrated_probability?: boolean
  trigger_condition: string
  price_target?: number | null
  price_target_pct?: number | null
  supporting_factors?: string[]
  opposing_factors?: string[]
}

export interface ScreenerResponse {
  market: "GLOBAL" | "US" | "SGX" | "IDX"
  as_of: string
  universe_size: number
  filters: Record<string, number | string | null>
  rows: LayerStockRow[]
}

export interface SectorRow {
  sector: string
  avg_change_percent: number | null
  count: number
  best?: string | null
  worst?: string | null
  by_market?: Record<string, number>
}

export interface SectorsResponse {
  market: "GLOBAL" | "US" | "SGX" | "IDX"
  as_of: string
  sectors: SectorRow[]
}

export interface SecurityMasterItem {
  ticker: string
  name: string
  exchange: string
  currency: string
  asset_type?: string
  sector?: string | null
  industry?: string | null
  isin?: string | null
  cik?: string | null
  is_primary?: boolean
  is_active?: boolean
}

export interface SecurityMasterResponse {
  total: number
  securities: SecurityMasterItem[]
  as_of: string
}

export interface StageInfo {
  stage_number: number
  stage_name: string
  bias: string
  confidence_pct: number
  description: string
}

export interface StockFiling {
  form: string
  filed: string
  period?: string | null
  url: string
}

export interface StockFilingsResponse {
  ticker: string
  status: "ok" | "not_connected"
  source: string
  as_of: string
  reason?: string | null
  items: StockFiling[]
}

export interface StockHistoryResponse {
  ticker: string
  period: string
  data: HistoryPoint[]
}

export interface StockNewsItem {
  title: string
  link: string
  source: string
  published_at?: string | null
  published_display?: string | null
}

export interface StockNewsResponse {
  ticker: string
  status: "ok" | "not_connected"
  source: string
  as_of: string
  reason?: string | null
  items: StockNewsItem[]
}

export interface StockQuoteResponse {
  ticker: string
  company_name: string
  current_price: number
  previous_close: number
  change: number
  change_percent: number
  market_cap?: number | null
  volume?: number | null
  day_high?: number | null
  day_low?: number | null
  fifty_two_week_high?: number | null
  fifty_two_week_low?: number | null
  currency?: string
  is_stale?: boolean
  is_idx?: boolean
  ara_price?: number | null
  arb_price?: number | null
  tick_size?: number | null
  lot_size?: number
  fifty_two_week_position?: number | null
  sector?: string | null
  industry?: string | null
  distance_from_52w_high?: number | null
  distance_from_52w_low?: number | null
  sparkline_7d?: number[]
  change_7d_percent?: number | null
  source?: string | null
  as_of?: string | null
  feed_type?: "live" | "delayed" | "close" | null
  delay_minutes?: number | null
}

export interface StockResultsResponse {
  ticker: string
  status: "ok" | "not_connected"
  source: string
  as_of: string
  reason?: string | null
  items: CompanyQuarter[]
  currency?: string | null
  next_earnings?: string | null
  next_ex_dividend?: string | null
}

export interface StockSearchResult {
  ticker: string
  name: string
  exchange: string
  type?: string
  currency?: string
  is_primary?: boolean
}

export interface TopMover {
  ticker: string
  company_name: string
  current_price: number
  change_percent: number
  currency?: string
}

export interface TradePlan {
  verdict: string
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

export interface TreasuryCurve {
  source: string
  as_of_date?: string | null
  curve: TreasuryPoint[]
  spread_10y_2y?: number | null
}

export interface TreasuryPoint {
  tenor: string
  yield_pct?: number | null
  yield_1m_ago_pct?: number | null
  change_1m_bps?: number | null
}

export interface UnavailableFeed {
  source: string
  market: "US" | "SGX" | "IDX"
  reason: string
}

export interface UnusualMover {
  ticker: string
  name: string
  exchange: string
  current_price: number
  change_percent: number
  daily_volatility_1y: number
  z_score_shock: number
  direction: string
}

export interface ValidationError {
  loc: (string | number)[]
  msg: string
  type: string
  input?: unknown
  ctx?: Record<string, unknown>
}

export interface VsaMetrics {
  up_down_volume_ratio_20d: number
  participation_status: string
  is_selling_climax?: boolean
  is_stopping_volume?: boolean
  is_absorption?: boolean
  volume_surge_ratio: number
}

export interface WatchlistAddRequest {
  ticker: string
}

export interface WatchlistCorrelationRequest {
  tickers?: string[]
  frequency?: string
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

export interface WatchlistItem {
  ticker: string
  added_at: string
}

export interface WatchlistStateResponse {
  owner_id: string
  tickers: string[]
  items?: WatchlistItem[]
}

export interface WatchlistSyncRequest {
  tickers?: string[]
}

export interface YieldCurvePoint {
  tenor: string
  yield_rate: number
  change_bps?: number | null
  country: string
  source?: string
}
