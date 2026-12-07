import { listingOf, type Registry } from '@/lib/instruments'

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

/** Layer market of a ticker, from its registry listing (S3); listings outside US/SGX/IDX (e.g. LSE) → null. */
export function getTickerMarket(ticker: string, registry?: Registry): Market | null {
  const market = listingOf(ticker, registry)?.market
  return market && (MARKETS as readonly string[]).includes(market) ? (market as Market) : null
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

// Exchange sessions and holidays come from the API (/api/v1/markets, see lib/sessions.ts): S2.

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

