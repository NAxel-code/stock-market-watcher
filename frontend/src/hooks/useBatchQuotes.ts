import { useQuery } from '@tanstack/react-query'
import { fetchBatchQuotes } from '@/lib/api'
import { useQuoteRefreshInterval } from '@/hooks/useMarketProfiles'
import type { StockQuote } from '@/types/stock'

export function useBatchQuotes(tickers: string[]) {
  const refreshInterval = useQuoteRefreshInterval(tickers)
  return useQuery<StockQuote[], Error>({
    queryKey: ['batch', tickers.join(',')],
    queryFn: () => fetchBatchQuotes(tickers),
    refetchInterval: refreshInterval,
    staleTime: 30_000,
    enabled: tickers.length > 0,
    retry: 2,
  })
}
