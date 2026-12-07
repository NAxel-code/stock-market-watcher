import { create } from 'zustand'
import { fetchInstruments } from '@/lib/api'
import type { Instrument } from '@/types/stock'

/**
 * S3: a ticker's listing market and currency come from the API's instrument registry (D5).
 *
 * A ticker the registry does not hold is placed only by the Yahoo exchange code of a market the API's search
 * covers (B8): `.JK` IDX, `.SI` SGX, a plain symbol US. Anything else (other exchanges, FX, futures, indexes the
 * registry lacks) has no known listing and returns null, so pages show it as unplaced instead of guessing.
 */
export type ListingMarket = Instrument['market']
export interface Listing {
  market: ListingMarket
  currency: string
}
export type Registry = Record<string, Instrument>

interface InstrumentStore {
  byTicker: Registry
  load: () => Promise<void>
}

export const useInstrumentStore = create<InstrumentStore>((set) => ({
  byTicker: {},
  load: async () => {
    try {
      const { instruments } = await fetchInstruments()
      set({ byTicker: Object.fromEntries(instruments.map((i) => [i.ticker.toUpperCase(), i])) })
    } catch {
      // Registry not connected: unknown tickers fall back to the exchange code only (see listingOf).
    }
  },
}))

export function listingOf(ticker: string, registry: Registry = useInstrumentStore.getState().byTicker): Listing | null {
  const t = ticker.trim().toUpperCase()
  const inst = registry[t]
  if (inst) return { market: inst.market, currency: inst.currency.toUpperCase() }
  if (t.endsWith('.JK')) return { market: 'IDX', currency: 'IDR' }
  if (t.endsWith('.SI')) return { market: 'SGX', currency: 'SGD' }
  if (/^[A-Z]{1,5}(-[A-Z])?$/.test(t)) return { market: 'US', currency: 'USD' }
  return null
}

/** Registry stocks of one listing market, optionally limited to some sectors, in registry order. */
export function registryStocks(registry: Registry, market: ListingMarket, sectors?: readonly string[]): Instrument[] {
  return Object.values(registry).filter(
    (i) => i.market === market && i.type === 'stock' && (!sectors || sectors.includes(i.sector))
  )
}

/** Subscribes the component to the registry, so its listings update when the registry arrives. */
export function useListingOf(): (ticker: string) => Listing | null {
  const registry = useInstrumentStore((s) => s.byTicker)
  return (ticker: string) => listingOf(ticker, registry)
}
