import type {
  AuthTokenResponse,
  AuthUserProfile,
  CalendarEventsResponse,
  FXRatesResponse,
  FXSnapshot,
  InstrumentsResponse,
  MarketProfilesResponse,
  MacroIntelligenceResponse,
  MarketParamCode,
  MarketStatusResponse,
  MarketSummary,
  ModelsOverviewResponse,
  MoversResponse,
  NewsFeedResponse,
  Period,
  PortfolioAnalysisResponse,
  PortfolioHoldingItem,
  PriceAlert,
  ScreenerResponse,
  SectorsResponse,
  StockDeskResponse,
  StockFilings,
  StockHistory,
  StockNews,
  StockQuote,
  StockResults,
  StockSearchResult,
  WatchlistCorrelationResponse,
  WatchlistStateResponse,
} from '@/types/stock'

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL !== undefined
    ? process.env.NEXT_PUBLIC_API_URL
    : process.env.NODE_ENV === 'production'
    ? ''
    : 'http://localhost:8000'

// Storage keys keep the pre-rebrand name (P11): renaming one would sign people out or drop their saved data.
export const AUTH_TOKEN_KEY = 'stockpulse_auth_token'
export const WORKSPACE_ID_KEY = 'stockpulse_workspace_id'

export function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (typeof window === 'undefined') return headers

  try {
    const token = window.localStorage.getItem(AUTH_TOKEN_KEY)
    if (token) {
      headers.Authorization = `Bearer ${token}`
    }
    const wsId = window.localStorage.getItem(WORKSPACE_ID_KEY)
    if (wsId) {
      headers['X-Workspace-ID'] = wsId
    }
  } catch {
    // Ignore storage access errors in restricted frames
  }
  return headers
}

export function ensureClientWorkspaceId(): string {
  if (typeof window === 'undefined') return 'default'
  try {
    let existing = window.localStorage.getItem(WORKSPACE_ID_KEY)
    if (!existing) {
      // A3: the workspace ID is the only key to a guest's private holdings, so it must not be guessable.
      existing = `ws-${crypto.randomUUID()}`
      window.localStorage.setItem(WORKSPACE_ID_KEY, existing)
    }
    return existing
  } catch {
    return 'default'
  }
}

async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const baseHeaders = getAuthHeaders()
  const res = await fetch(`${API_URL}${path}`, {
    headers: options?.headers ? { ...baseHeaders, ...options.headers } : baseHeaders,
    next: { revalidate: 0 },
    ...options,
  })
  if (!res.ok) {
    const error = await res.json().catch(() => ({ error: res.statusText }))
    throw new Error(error.error ?? error.detail ?? `API error ${res.status}`)
  }
  return res.json() as Promise<T>
}

/**
 * A4: EventSource cannot send headers, so the stream URL carries a short-lived,
 * stream-only ticket instead of the login token or workspace ID.
 */
export const fetchStreamTicket = (): Promise<{ ticket: string; expires_in: number }> =>
  apiFetch('/api/v1/stream/ticket', { method: 'POST' })

export function getStreamQuotesUrl(tickers: string[], ticket?: string | null): string {
  const params = new URLSearchParams()
  if (tickers.length > 0) {
    params.set('tickers', tickers.join(','))
  }
  if (ticket) params.set('ticket', ticket)
  return `${API_URL}/api/v1/stream/quotes?${params.toString()}`
}

export const fetchStockQuote = (ticker: string): Promise<StockQuote> =>
  apiFetch<StockQuote>(`/api/v1/stocks/${encodeURIComponent(ticker)}/quote`)

export const fetchStockHistory = (ticker: string, period: Period): Promise<StockHistory> =>
  apiFetch<StockHistory>(`/api/v1/stocks/${encodeURIComponent(ticker)}/history?period=${period}`)

export const fetchStockResults = (ticker: string): Promise<StockResults> =>
  apiFetch<StockResults>(`/api/v1/stocks/${encodeURIComponent(ticker)}/results`)

export const fetchStockNews = (ticker: string): Promise<StockNews> =>
  apiFetch<StockNews>(`/api/v1/stocks/${encodeURIComponent(ticker)}/news`)

export const fetchStockFilings = (ticker: string): Promise<StockFilings> =>
  apiFetch<StockFilings>(`/api/v1/stocks/${encodeURIComponent(ticker)}/filings`)

export const fetchStockDesk = (ticker: string): Promise<StockDeskResponse> =>
  apiFetch<StockDeskResponse>(`/api/v1/stocks/${encodeURIComponent(ticker)}/desk`)

export const fetchStockBacktest = (
  ticker: string,
  period: '1y' | '2y' | '5y' = '2y'
): Promise<import('@/types/stock').BacktestResponse> =>
  apiFetch<import('@/types/stock').BacktestResponse>(
    `/api/v1/stocks/${encodeURIComponent(ticker)}/backtest?period=${period}`
  )

export const fetchBatchQuotes = (tickers: string[]): Promise<StockQuote[]> =>
  apiFetch<StockQuote[]>(`/api/v1/stocks/batch?tickers=${tickers.join(',')}`)

export const searchTickers = (query: string): Promise<StockSearchResult[]> =>
  apiFetch<StockSearchResult[]>(`/api/v1/stocks/search?q=${encodeURIComponent(query)}`)

export const fetchMarketSummary = (): Promise<MarketSummary> =>
  apiFetch<MarketSummary>('/api/v1/market/summary')

export const fetchMarketStatus = (): Promise<MarketStatusResponse> =>
  apiFetch<MarketStatusResponse>('/api/v1/market/status')

export const fetchDefaultWatchlist = (): Promise<string[]> =>
  apiFetch<string[]>('/api/v1/watchlist/default')

export const fetchCloudWatchlist = (): Promise<WatchlistStateResponse> =>
  apiFetch<WatchlistStateResponse>('/api/v1/watchlist')

export const addCloudWatchlistTicker = (ticker: string): Promise<WatchlistStateResponse> =>
  apiFetch<WatchlistStateResponse>('/api/v1/watchlist/items', {
    method: 'POST',
    body: JSON.stringify({ ticker }),
  })

export const removeCloudWatchlistTicker = (ticker: string): Promise<WatchlistStateResponse> =>
  apiFetch<WatchlistStateResponse>(`/api/v1/watchlist/items/${encodeURIComponent(ticker)}`, {
    method: 'DELETE',
  })

export const syncCloudWatchlist = (tickers: string[]): Promise<WatchlistStateResponse> =>
  apiFetch<WatchlistStateResponse>('/api/v1/watchlist/sync', {
    method: 'POST',
    body: JSON.stringify({ tickers }),
  })

export const validateTicker = (ticker: string): Promise<{ valid: boolean; ticker: string; name: string }> =>
  validateTickerPost(ticker)

export async function validateTickerPost(ticker: string): Promise<{ valid: boolean; ticker: string; name: string }> {
  return apiFetch<{ valid: boolean; ticker: string; name: string }>('/api/v1/watchlist/validate', {
    method: 'POST',
    body: JSON.stringify({ ticker }),
  })
}

// Auth APIs
export const registerAccount = (payload: {
  email: string
  password: string
  display_name?: string
  workspace_id?: string
}): Promise<AuthTokenResponse> =>
  apiFetch<AuthTokenResponse>('/api/v1/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const loginAccount = (payload: {
  email: string
  password: string
  workspace_id?: string
}): Promise<AuthTokenResponse> =>
  apiFetch<AuthTokenResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const loginAdminAccount = (payload: { email: string; password: string; otp: string }): Promise<AuthTokenResponse> =>
  apiFetch<AuthTokenResponse>('/api/v1/auth/admin/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

/** SEC4: ends the session on the server, so a copy of the token stops working. */
export const logoutAccount = (): Promise<{ status: string }> =>
  apiFetch<{ status: string }>('/api/v1/auth/logout', { method: 'POST' })

export const fetchCurrentUser = (): Promise<AuthUserProfile> =>
  apiFetch<AuthUserProfile>('/api/v1/auth/me')

// Price Alert APIs
export const fetchAlerts = (): Promise<PriceAlert[]> =>
  apiFetch<PriceAlert[]>('/api/v1/alerts')

export const fetchTriggeredAlerts = (): Promise<PriceAlert[]> =>
  apiFetch<PriceAlert[]>('/api/v1/alerts/triggered')

export const createAlert = (payload: { ticker: string; target_price: number; condition: 'ABOVE' | 'BELOW' }): Promise<PriceAlert> =>
  apiFetch<PriceAlert>('/api/v1/alerts', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const deleteAlert = (id: string): Promise<{ status: string }> =>
  apiFetch<{ status: string }>(`/api/v1/alerts/${id}`, {
    method: 'DELETE',
  })

export const evaluateAlerts = (): Promise<Array<{ alert_id: string; ticker: string; message: string }>> =>
  apiFetch<Array<{ alert_id: string; ticker: string; message: string }>>('/api/v1/alerts/evaluate', {
    method: 'POST',
  })

export const fetchWatchlistCorrelation = (
  tickers: string[] = []
): Promise<WatchlistCorrelationResponse> =>
  apiFetch<WatchlistCorrelationResponse>('/api/v1/watchlist/correlation', {
    method: 'POST',
    body: JSON.stringify({ tickers }),
  })

export const fetchFXRates = (): Promise<FXRatesResponse> =>
  apiFetch<FXRatesResponse>('/api/v1/market/fx')

/** S2: exchange sessions and holidays, worked out by the API (market profiles). */
export const fetchMarketProfiles = (): Promise<MarketProfilesResponse> =>
  apiFetch<MarketProfilesResponse>('/api/v1/markets')

/** S3: the instrument registry; listing market and currency are looked up here, not guessed from the suffix. */
export const fetchInstruments = (): Promise<InstrumentsResponse> => apiFetch<InstrumentsResponse>('/api/v1/instruments')

/** S1: the one FX snapshot (D4); pairs that are not connected carry a reason and no rate. */
export const fetchFXSnapshot = (): Promise<FXSnapshot> => apiFetch<FXSnapshot>('/api/v1/fx')

export const fetchDefaultPortfolio = (): Promise<PortfolioHoldingItem[]> =>
  apiFetch<PortfolioHoldingItem[]>('/api/v1/portfolio/default')

export const fetchPersistedHoldings = (): Promise<PortfolioHoldingItem[]> =>
  apiFetch<PortfolioHoldingItem[]>('/api/v1/portfolio/holdings')

export const upsertPersistedHolding = (holding: PortfolioHoldingItem): Promise<PortfolioHoldingItem> =>
  apiFetch<PortfolioHoldingItem>('/api/v1/portfolio/holdings', {
    method: 'POST',
    body: JSON.stringify(holding),
  })

export const replacePersistedHoldings = (holdings: PortfolioHoldingItem[]): Promise<PortfolioHoldingItem[]> =>
  apiFetch<PortfolioHoldingItem[]>('/api/v1/portfolio/holdings', {
    method: 'PUT',
    body: JSON.stringify({ holdings }),
  })

export const deletePersistedHolding = (holdingId: string): Promise<{ status: string }> =>
  apiFetch<{ status: string }>(`/api/v1/portfolio/holdings/${encodeURIComponent(holdingId)}`, {
    method: 'DELETE',
  })

export const resetPersistedHoldings = (): Promise<PortfolioHoldingItem[]> =>
  apiFetch<PortfolioHoldingItem[]>('/api/v1/portfolio/holdings/reset', {
    method: 'POST',
  })

export const fetchPortfolioAnalysis = (baseCurrency: string = 'USD'): Promise<PortfolioAnalysisResponse> =>
  apiFetch<PortfolioAnalysisResponse>(`/api/v1/portfolio/analyze?base_currency=${encodeURIComponent(baseCurrency)}`)

export const analyzeCustomPortfolio = (
  holdings: PortfolioHoldingItem[],
  baseCurrency: string = 'USD',
  market: 'US' | 'SGX' | 'IDX' | null = null
): Promise<PortfolioAnalysisResponse> =>
  apiFetch<PortfolioAnalysisResponse>('/api/v1/portfolio/analyze', {
    method: 'POST',
    body: JSON.stringify({ holdings, base_currency: baseCurrency, market }),
  })

export const fetchMacroIntelligence = (market: MarketParamCode = 'GLOBAL'): Promise<MacroIntelligenceResponse> =>
  apiFetch<MacroIntelligenceResponse>(`/api/v1/market/macro?market=${market}`)

export const fetchNewsFeed = (lens: string = 'ALL', market: MarketParamCode = 'GLOBAL'): Promise<NewsFeedResponse> =>
  apiFetch<NewsFeedResponse>(`/api/v1/market/news?lens=${encodeURIComponent(lens)}&market=${market}`)

export const fetchCalendarEvents = (market: MarketParamCode = 'GLOBAL'): Promise<CalendarEventsResponse> =>
  apiFetch<CalendarEventsResponse>(`/api/v1/market/calendar?market=${market}`)

export const fetchModelsOverview = (
  baseCurrency: string = 'USD',
  market: MarketParamCode = 'GLOBAL'
): Promise<ModelsOverviewResponse> =>
  apiFetch<ModelsOverviewResponse>(
    `/api/v1/market/models?base_currency=${encodeURIComponent(baseCurrency)}&market=${market}`
  )

export const fetchMarketMovers = (market: MarketParamCode): Promise<MoversResponse> =>
  apiFetch<MoversResponse>(`/api/v1/market/movers?market=${market}`)

export const fetchMarketSectors = (market: MarketParamCode): Promise<SectorsResponse> =>
  apiFetch<SectorsResponse>(`/api/v1/market/sectors?market=${market}`)

export interface ScreenerFilters {
  maxFromHigh?: number | null
  minChange?: number | null
  sector?: string | null
}

export const fetchMarketScreener = (market: MarketParamCode, filters: ScreenerFilters = {}): Promise<ScreenerResponse> => {
  const params = new URLSearchParams({ market })
  if (filters.maxFromHigh != null) params.set('max_from_high', String(filters.maxFromHigh))
  if (filters.minChange != null) params.set('min_change', String(filters.minChange))
  if (filters.sector) params.set('sector', filters.sector)
  return apiFetch<ScreenerResponse>(`/api/v1/market/screener?${params.toString()}`)
}
