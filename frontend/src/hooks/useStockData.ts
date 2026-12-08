import { useQuery } from '@tanstack/react-query'
import { fetchStockQuote } from '@/lib/api'
import { useQuoteRefreshInterval } from '@/hooks/useMarketProfiles'
import type { StockQuote } from '@/types/stock'

export function useStockData(ticker: string) {
  const refreshInterval = useQuoteRefreshInterval([ticker])
  return useQuery<StockQuote, Error>({
    queryKey: ['quote', ticker],
    queryFn: () => fetchStockQuote(ticker),
    refetchInterval: refreshInterval,
    staleTime: 30_000,
    enabled: Boolean(ticker),
    retry: 3,
  })
}
