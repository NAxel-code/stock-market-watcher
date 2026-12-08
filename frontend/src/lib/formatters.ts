import { listingOf } from '@/lib/instruments'
import { getTickerMarket } from '@/lib/markets'

/**
 * S5: the one home for number formatting. Rupiah has no decimals and comma grouping (Rp 6,100); Singapore
 * prices under S$1 keep three decimals, the SGX tick (S$0.515); everything else two. With no known currency
 * (`null`) the amount is shown without a symbol rather than with a guessed one.
 */
export function formatCurrency(value: number, currency: string | null = 'USD'): string {
  if (currency === null) return formatNumber(value, 2)
  const curr = currency.toUpperCase()
  const sign = value < 0 ? '-' : ''
  const abs = Math.abs(value)
  if (curr === 'IDR') return `${sign}Rp ${formatNumber(Math.round(abs), 0)}`
  if (curr === 'SGD') return `${sign}S$${formatNumber(abs, abs > 0 && abs < 1 ? 3 : 2)}`
  if (curr === 'JPY') return `${sign}¥${formatNumber(Math.round(abs), 0)}`
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: curr,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value)
}

/** Plain number with comma grouping and a fixed number of decimals. */
export function formatNumber(value: number, decimals = 2): string {
  return new Intl.NumberFormat('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(value)
}

/** An amount converted into another currency, marked as approximate. */
export function formatConvertedPrice(amount: number, currency: string): string {
  return `≈ ${formatCurrency(amount, currency)}`
}

/** S5: ticker without its Yahoo exchange code (BBCA.JK -> BBCA, D05.SI -> D05) for event lists and grids. */
export function bareTicker(ticker: string): string {
  return ticker.replace(/\.(JK|SI|L)$/i, '')
}

/** Calendar event title with the bare ticker (the API writes "BBCA.JK Earnings Release"). */
export function formatEventTitle(event: { event: string; ticker: string | null }): string {
  return event.ticker ? event.event.replace(event.ticker, bareTicker(event.ticker)) : event.event
}

export function formatCompactCurrency(value: number, currency = 'USD'): string {
  const curr = currency.toUpperCase()
  const sign = value < 0 ? '-' : ''
  const abs = Math.abs(value)
  if (curr === 'IDR') {
    if (abs >= 1e9) return `${sign}Rp ${(abs / 1e9).toFixed(2)}B`
    if (abs >= 1e6) return `${sign}Rp ${(abs / 1e6).toFixed(1)}M`
    if (abs >= 1e3) return `${sign}Rp ${(abs / 1e3).toFixed(0)}k`
    return `${sign}Rp ${Math.round(abs).toLocaleString('id-ID')}`
  }
  const prefix = curr === 'SGD' ? 'S$' : curr === 'JPY' ? '¥' : '$'
  if (abs >= 1e9) return `${sign}${prefix}${(abs / 1e9).toFixed(2)}B`
  if (abs >= 1e6) return `${sign}${prefix}${(abs / 1e6).toFixed(1)}M`
  if (abs >= 1e3) return `${sign}${prefix}${(abs / 1e3).toFixed(1)}k`
  return `${sign}${prefix}${abs.toFixed(0)}`
}

/**
 * Format market index points (e.g. S&P 500, NASDAQ, Dow Jones, IHSG, STI).
 * Indices are NOT currency amounts and must not display $ or Rp symbols.
 */
export function formatIndexPoints(value: number): string {
  return new Intl.NumberFormat('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value)
}

/**
 * Currency of a stock item: the API's own `currency` field, else the ticker's registry listing (S3);
 * null when neither knows, never a guess from the suffix.
 */
export function getStockCurrency(item?: { ticker?: string; currency?: string } | string | null): string | null {
  if (!item) return null
  if (typeof item === 'object' && item.currency) return item.currency.toUpperCase()
  const ticker = typeof item === 'string' ? item : item.ticker || ''
  return listingOf(ticker)?.currency ?? null
}

export function formatPercent(value: number): string {
  const sign = value >= 0 ? '+' : ''
  return `${sign}${value.toFixed(2)}%`
}

export function formatVolume(value: number): string {
  if (value >= 1e9) return `${(value / 1e9).toFixed(1)}B`
  if (value >= 1e6) return `${(value / 1e6).toFixed(1)}M`
  if (value >= 1e3) return `${(value / 1e3).toFixed(1)}K`
  return value.toString()
}

export function formatMarketCap(value?: number, currency = 'USD'): string {
  if (!value) return 'N/A'
  const curr = currency.toUpperCase()
  if (curr === 'IDR') {
    if (value >= 1e12) return `Rp ${(value / 1e12).toFixed(2)} T`
    if (value >= 1e9) return `Rp ${(value / 1e9).toFixed(2)} M`
    if (value >= 1e6) return `Rp ${(value / 1e6).toFixed(2)} Jt`
    return `Rp ${value.toLocaleString('id-ID')}`
  }
  if (curr === 'SGD') {
    if (value >= 1e12) return `S$${(value / 1e12).toFixed(2)}T`
    if (value >= 1e9) return `S$${(value / 1e9).toFixed(2)}B`
    if (value >= 1e6) return `S$${(value / 1e6).toFixed(2)}M`
    return `S$${value.toFixed(2)}`
  }
  if (value >= 1e12) return `$${(value / 1e12).toFixed(2)}T`
  if (value >= 1e9) return `$${(value / 1e9).toFixed(2)}B`
  if (value >= 1e6) return `$${(value / 1e6).toFixed(2)}M`
  return `$${value.toFixed(2)}`
}

/**
 * A statement figure (revenue, net income), compact and signed, in its reporting currency. A currency without a
 * symbol rule here is written as a code after the number; with no currency from the source, no symbol at all.
 */
export function formatStatementAmount(value: number | null | undefined, currency: string | null | undefined): string {
  if (value === null || value === undefined) return '—'
  const abs = Math.abs(value)
  const curr = currency?.toUpperCase() ?? null
  const body =
    curr && ['USD', 'SGD', 'IDR'].includes(curr) && abs > 0
      ? formatMarketCap(abs, curr)
      : `${formatVolume(abs)}${curr ? ` ${curr}` : ''}`
  return value < 0 ? `-${body}` : body
}

/** An ISO day (2027-02-10) as "10 Feb 2027", read as a calendar day, not shifted by the browser's time zone. */
export function formatDay(iso: string): string {
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso)
  if (Number.isNaN(d.getTime())) return iso
  return new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(d)
}

/** Calculate total stock value for Indonesian lot size (1 lot = 100 shares) */
export function calculateLotValue(pricePerShare: number, lots: number): number {
  return pricePerShare * lots * 100
}

/**
 * Official IDX (Bursa Efek Indonesia / BEI) Fraksi Harga (Tick Size) rules:
 * - Price < Rp 200: Tick Size Rp 1
 * - Rp 200 <= Price < Rp 500: Tick Size Rp 2
 * - Rp 500 <= Price < Rp 2,000: Tick Size Rp 5
 * - Rp 2,000 <= Price < Rp 5,000: Tick Size Rp 10
 * - Price >= Rp 5,000: Tick Size Rp 25
 */
export function getIdxTickSize(price: number): number {
  if (price <= 0) return 1
  if (price < 200) return 1
  if (price < 500) return 2
  if (price < 2000) return 5
  if (price < 5000) return 10
  return 25
}

/**
 * Snaps a given price to the nearest valid IDX tick according to BEI rules.
 */
export function snapToIdxTick(price: number, roundUp = false): number {
  if (price <= 0) return 0
  const tick = getIdxTickSize(price)
  if (roundUp) {
    return Math.ceil(price / tick) * tick
  }
  return Math.round(price / tick) * tick
}

/**
 * Increment or decrement an IDX price by a given number of ticks,
 * dynamically adjusting tick boundaries as price crosses thresholds.
 * When stepping down, uses the tick size of the range below (e.g. 5000 -> 4990).
 */
export function stepIdxPrice(currentPrice: number, steps: number): number {
  let price = snapToIdxTick(currentPrice)
  const dir = steps > 0 ? 1 : -1
  const count = Math.abs(steps)

  for (let i = 0; i < count; i++) {
    const tick = dir > 0 ? getIdxTickSize(price) : getIdxTickSize(price - 1)
    price = price + dir * tick
    if (price < 1) {
      price = 1
      break
    }
  }

  return price
}

/** Market-specific broker fee rate (IDX: 0.15%/0.25%, SGX: 0.08%, US: 0%) */
export function getBrokerFeeRate(
  ticker: string,
  currency: 'IDR' | 'USD' | 'SGD' | string,
  side: 'BUY' | 'SELL' | 'buy' | 'sell'
): number {
  const market = getTickerMarket(ticker)
  const curr = currency.toUpperCase()
  const isBuy = side.toUpperCase() === 'BUY'

  if (market === 'IDX' || curr === 'IDR') {
    return isBuy ? 0.0015 : 0.0025
  }
  if (market === 'SGX' || curr === 'SGD') {
    return 0.0008
  }
  return 0.0
}

/** Round broker fee appropriately (whole Rupiah for IDR, 2 decimals for USD/SGD) */
export function roundBrokerFee(fee: number, currency: 'IDR' | 'USD' | 'SGD' | string): number {
  const curr = currency.toUpperCase()
  if (curr === 'IDR' || curr === 'JPY') {
    return Math.round(fee)
  }
  return Math.round(fee * 100) / 100
}

/** Calculate estimated broker fee for Indonesia (standard 0.15% buy, 0.25% sell) */
export function calculateEstimatedFee(value: number, type: 'buy' | 'sell' = 'buy'): number {
  const rate = type === 'buy' ? 0.0015 : 0.0025
  return Math.round(value * rate)
}
