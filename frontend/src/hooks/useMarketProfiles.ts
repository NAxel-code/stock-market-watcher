import { useSyncExternalStore } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchMarketProfiles } from '@/lib/api'
import { listingOf } from '@/lib/instruments'
import { sessionState } from '@/lib/sessions'
import type { MarketProfile } from '@/types/stock'

const OPEN_REFRESH_MS = 60_000
const CLOSED_REFRESH_MS = 15 * 60_000

const noSubscription = () => () => {}

/**
 * False while React hydrates the server's HTML. The navbar starts the profiles request in the layout, and when it
 * answers before a page finishes hydrating, rendering it would not match the server HTML (Global overview's
 * benchmark names did). The profiles are shown from the render after hydration.
 */
function useHydrated(): boolean {
  return useSyncExternalStore(noSubscription, () => true, () => false)
}

export function useMarketProfiles(): MarketProfile[] | null {
  const hydrated = useHydrated()
  const { data } = useQuery({
    queryKey: ['markets', 'profiles'],
    queryFn: fetchMarketProfiles,
    staleTime: 5 * 60_000,
    refetchInterval: 15 * 60_000,
  })
  return hydrated ? data?.markets ?? null : null
}

/** S2: market profiles (sessions, holidays) from the API; one request shared by every session indicator. */
export function useMarketProfile(code: string): MarketProfile | null {
  return useMarketProfiles()?.find((m) => m.code === code) ?? null
}

/**
 * Quote refresh interval for `tickers`: every minute while any of their listing markets is in session (per the
 * API's sessions), every 15 minutes once all are closed. Until the sessions arrive it refreshes every minute.
 */
export function quoteRefreshInterval(tickers: string[], profiles: MarketProfile[] | null, now: Date): number {
  if (!profiles) return OPEN_REFRESH_MS
  const markets = new Set(tickers.map((t) => listingOf(t)?.market))
  const open = profiles.some((p) => markets.has(p.code) && sessionState(p, now).open)
  return open ? OPEN_REFRESH_MS : CLOSED_REFRESH_MS
}

export function useQuoteRefreshInterval(tickers: string[]): () => number {
  const profiles = useMarketProfiles()
  return () => quoteRefreshInterval(tickers, profiles, new Date())
}
