import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import { fetchFXSnapshot } from '@/lib/api'
import { useUIStore } from '@/stores/useUIStore'
import type { FXSnapshot } from '@/types/stock'

/** S1: keeps the store's FX rates equal to the API snapshot; pairs that are not connected are left out. */
export function useFXRates() {
  const setFXRates = useUIStore((state) => state.setFXRates)

  const query = useQuery<FXSnapshot, Error>({
    queryKey: ['fx', 'snapshot'],
    queryFn: fetchFXSnapshot,
    refetchInterval: 60_000,
    staleTime: 45_000,
    retry: 2,
  })

  useEffect(() => {
    if (query.data) setFXRates(ratesFromSnapshot(query.data))
  }, [query.data, setFXRates])

  return query
}

export function ratesFromSnapshot(snapshot: FXSnapshot): Record<string, number> {
  const rates: Record<string, number> = {}
  for (const p of snapshot.pairs) {
    if (p.status === 'ok' && p.rate !== null && p.rate > 0) rates[p.pair] = p.rate
  }
  return rates
}
