import type { PortfolioHoldingItem } from '@/types/stock'

const key = (h: PortfolioHoldingItem) => `${h.ticker.toUpperCase()}|${h.shares}|${h.cost_basis}`

/** True while the holdings are still an untouched copy of the public sample portfolio (P5). */
export function isSampleHoldings(holdings: PortfolioHoldingItem[], sample: PortfolioHoldingItem[]): boolean {
  if (holdings.length === 0 || holdings.length !== sample.length) return false
  const sampleKeys = new Set(sample.map(key))
  return holdings.every((h) => sampleKeys.has(key(h)))
}
