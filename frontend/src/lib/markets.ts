/** Market layers (Global · US · SGX · IDX): one source of truth for routing, filtering and sessions. */

export const LAYERS = ['global', 'us', 'sgx', 'idx'] as const
export type Layer = (typeof LAYERS)[number]

export const MARKETS = ['US', 'SGX', 'IDX'] as const
export type Market = (typeof MARKETS)[number]

export const LAYER_PAGES = [
  'overview',
  'portfolio',
  'watchlist',
  'movers',
  'map',
  'sectors',
  'screener',
  'calendar',
  'news',
  'macro',
  'models',
] as const
export type LayerPage = (typeof LAYER_PAGES)[number]

export type LayerApiParam = 'GLOBAL' | Market

/** Cookie remembering the last layer, read by `/` to redirect server-side. */
export const LAYER_COOKIE = 'sp_layer'
export const DEFAULT_LAYER: Layer = 'global'

export const LAYER_LABEL: Record<Layer, string> = { global: 'Global', us: 'US', sgx: 'SGX', idx: 'IDX' }

export interface MarketMeta {
  name: { en: string; id: string }
  exchange: string
  timeZone: string
  tzLabel: string
  currency: 'USD' | 'SGD' | 'IDR'
  index: string
  indexName: string
}

export const MARKET_META: Record<Market, MarketMeta> = {
  US: {
    name: { en: 'United States', id: 'Amerika Serikat' },
    exchange: 'NYSE · Nasdaq',
    timeZone: 'America/New_York',
    tzLabel: 'ET',
    currency: 'USD',
    index: '^GSPC',
    indexName: 'S&P 500',
  },
  SGX: {
    name: { en: 'Singapore', id: 'Singapura' },
    exchange: 'SGX',
    timeZone: 'Asia/Singapore',
    tzLabel: 'SGT',
    currency: 'SGD',
    index: '^STI',
    indexName: 'Straits Times Index',
  },
  IDX: {
    name: { en: 'Indonesia', id: 'Indonesia' },
    exchange: 'IDX (BEI)',
    timeZone: 'Asia/Jakarta',
    tzLabel: 'WIB',
    currency: 'IDR',
    index: '^JKSE',
    indexName: 'Jakarta Composite',
  },
}

export function isLayer(value: string | null | undefined): value is Layer {
  return typeof value === 'string' && (LAYERS as readonly string[]).includes(value)
}

export function isLayerPage(value: string | null | undefined): value is LayerPage {
  return typeof value === 'string' && (LAYER_PAGES as readonly string[]).includes(value)
}

const IDX_INDICES = new Set(['^JKSE', '^JKLQ45', '^JKII'])
const SGX_INDICES = new Set(['^STI'])

/** Market of a ticker: `.JK` IDX, `.SI` SGX, no suffix US; other listings (e.g. `.L`), FX and futures → null. */
export function getTickerMarket(ticker: string): Market | null {
  const t = ticker.trim().toUpperCase()
  if (t.startsWith('^')) {
    if (IDX_INDICES.has(t)) return 'IDX'
    if (SGX_INDICES.has(t)) return 'SGX'
    return 'US'
  }
  if (t.endsWith('.JK')) return 'IDX'
  if (t.endsWith('.SI')) return 'SGX'
  if (t.includes('.') || t.includes('=')) return null
  return 'US'
}

export function layerToMarket(layer: Layer): Market | null {
  return layer === 'global' ? null : (layer.toUpperCase() as Market)
}

export function marketToLayer(market: Market): Layer {
  return market.toLowerCase() as Layer
}

export function layerApiParam(layer: Layer): LayerApiParam {
  return layerToMarket(layer) ?? 'GLOBAL'
}

export function marketCurrency(market: Market): MarketMeta['currency'] {
  return MARKET_META[market].currency
}

/** Global keeps every ticker; a market layer keeps only its own listings. */
export function tickerInLayer(ticker: string, layer: Layer): boolean {
  const market = layerToMarket(layer)
  return market === null || getTickerMarket(ticker) === market
}

export function layerHref(layer: Layer, page: LayerPage = 'overview'): string {
  return `/${layer}/${page}`
}

export function layerFromPathname(pathname: string): { layer: Layer | null; page: LayerPage | null } {
  const [, first, second] = pathname.split('/')
  if (!isLayer(first)) return { layer: null, page: null }
  return { layer: first, page: isLayerPage(second) ? second : null }
}

// ---------------------------------------------------------------------------
// Exchange sessions (mirror backend/app/services/idx_rules.py)
// ---------------------------------------------------------------------------

/** Minutes from local midnight. */
export interface SessionWindow {
  start: number
  end: number
}

const hm = (h: number, m = 0) => h * 60 + m

/** Regular trading windows for a local weekday (0 = Sunday). Holidays are not modelled here. */
export function getSessionWindows(market: Market, weekday: number): SessionWindow[] {
  if (weekday === 0 || weekday === 6) return []
  if (market === 'US') return [{ start: hm(9, 30), end: hm(16) }]
  if (market === 'SGX') return [{ start: hm(9), end: hm(12) }, { start: hm(13), end: hm(17) }]
  if (weekday === 5) return [{ start: hm(9), end: hm(11, 30) }, { start: hm(14), end: hm(15, 49) }]
  return [{ start: hm(9), end: hm(12) }, { start: hm(13, 30), end: hm(15, 49) }]
}

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

export function getMarketLocalTime(market: Market, now: Date): { weekday: number; minutes: number } {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: MARKET_META[market].timeZone,
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(now)
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? ''
  return {
    weekday: WEEKDAYS.indexOf(get('weekday')),
    minutes: Number(get('hour')) * 60 + Number(get('minute')),
  }
}

/** Whether the regular session is running right now (local clock only; holidays ignored). */
export function isWithinSession(market: Market, now: Date): boolean {
  const { weekday, minutes } = getMarketLocalTime(market, now)
  return getSessionWindows(market, weekday).some((w) => minutes >= w.start && minutes < w.end)
}
