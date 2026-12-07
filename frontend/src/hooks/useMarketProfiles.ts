import { useQuery } from '@tanstack/react-query'
import { fetchMarketProfiles } from '@/lib/api'
import type { MarketProfile } from '@/types/stock'

/** S2: market profiles (sessions, holidays) from the API; one request shared by every session indicator. */
export function useMarketProfile(code: string): MarketProfile | null {
  const { data } = useQuery({
    queryKey: ['markets', 'profiles'],
    queryFn: fetchMarketProfiles,
    staleTime: 5 * 60_000,
    refetchInterval: 15 * 60_000,
  })
  return data?.markets.find((m) => m.code === code) ?? null
}
