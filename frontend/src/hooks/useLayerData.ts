import { useQuery } from '@tanstack/react-query'
import {
  fetchMarketMovers,
  fetchMarketScreener,
  fetchMarketSectors,
  type ScreenerFilters,
} from '@/lib/api'
import { layerApiParam, type Layer } from '@/lib/markets'

export function useMovers(layer: Layer) {
  return useQuery({
    queryKey: ['market-movers', layer],
    queryFn: () => fetchMarketMovers(layerApiParam(layer)),
    staleTime: 60_000,
    refetchInterval: 60_000,
  })
}

export function useSectors(layer: Layer) {
  return useQuery({
    queryKey: ['market-sectors', layer],
    queryFn: () => fetchMarketSectors(layerApiParam(layer)),
    staleTime: 60_000,
  })
}

/** Universe rows for a layer; with filters this is the live screener. */
export function useScreener(layer: Layer, filters: ScreenerFilters = {}) {
  return useQuery({
    queryKey: ['market-screener', layer, filters.maxFromHigh ?? null, filters.minChange ?? null, filters.sector ?? null],
    queryFn: () => fetchMarketScreener(layerApiParam(layer), filters),
    staleTime: 60_000,
  })
}
