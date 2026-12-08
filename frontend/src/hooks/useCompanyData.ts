import { useQuery } from '@tanstack/react-query'
import { fetchStockFilings, fetchStockNews, fetchStockResults } from '@/lib/api'

/** P1: the stock page's company blocks, each from its own API source (D1); none falls back to another stock. */
export function useStockResults(ticker: string) {
  return useQuery({ queryKey: ['stock-results', ticker], queryFn: () => fetchStockResults(ticker), staleTime: 3_600_000 })
}

export function useStockNews(ticker: string) {
  return useQuery({ queryKey: ['stock-news', ticker], queryFn: () => fetchStockNews(ticker), staleTime: 300_000 })
}

export function useStockFilings(ticker: string) {
  return useQuery({ queryKey: ['stock-filings', ticker], queryFn: () => fetchStockFilings(ticker), staleTime: 3_600_000 })
}
