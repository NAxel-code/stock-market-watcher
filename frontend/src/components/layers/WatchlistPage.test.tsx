import { describe, it, expect, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { PriceAlert, StockQuote } from '@/types/stock'

const fetchBatchQuotes = vi.fn()
const deleteAlert = vi.fn()
vi.mock('@/lib/api', () => ({
  fetchBatchQuotes: (...a: unknown[]) => fetchBatchQuotes(...a),
  deleteAlert: (...a: unknown[]) => deleteAlert(...a),
}))
vi.mock('@/components/features/DenoisedCorrelationHeatmap', () => ({ DenoisedCorrelationHeatmap: () => <div>heatmap</div> }))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

import { useUIStore } from '@/stores/useUIStore'
import { WatchlistPage } from './WatchlistPage'

const alert: PriceAlert = { id: 'a1', ticker: 'D05.SI', target_price: 40, condition: 'ABOVE', is_active: true, created_at: '2026-12-01' }
const quote = { ticker: 'D05.SI', company_name: 'DBS Group Holdings Ltd', current_price: 38.5, currency: 'SGD', change_percent: 0.5 } as StockQuote

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <WatchlistPage layer="global" />
    </QueryClientProvider>
  )
}

describe('WatchlistPage (Stage 4, page 5)', () => {
  beforeEach(() => {
    fetchBatchQuotes.mockReset()
    deleteAlert.mockReset()
    useUIStore.setState({ language: 'en', watchlist: ['D05.SI', 'O39.SI'], alerts: [alert] })
  })

  it('says so when the quotes request fails instead of showing dashes', async () => {
    fetchBatchQuotes.mockRejectedValue(new Error('down'))
    renderPage()
    expect(await screen.findByText('Live data could not be loaded.')).toBeInTheDocument()
  })

  it('marks a watched name the API sent no quote for', async () => {
    fetchBatchQuotes.mockResolvedValue([quote])
    renderPage()
    expect(await screen.findByText('DBS Group Holdings Ltd')).toBeInTheDocument()
    expect(screen.getByText(/No quote from the API/)).toBeInTheDocument()
  })

  it('shows an alert price in the listing currency', async () => {
    fetchBatchQuotes.mockResolvedValue([quote])
    renderPage()
    expect(await screen.findByText(/S\$\s?40\.00/)).toBeInTheDocument()
  })

  it('keeps an alert the server did not delete', async () => {
    fetchBatchQuotes.mockResolvedValue([quote])
    deleteAlert.mockRejectedValue(new Error('Alert not found'))
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Delete alert' }))
    await waitFor(() => expect(deleteAlert).toHaveBeenCalledWith('a1'))
    expect(useUIStore.getState().alerts).toHaveLength(1)
  })

  it('does not label the correlation as weekly and denoised by itself', async () => {
    fetchBatchQuotes.mockResolvedValue([quote])
    renderPage()
    expect(await screen.findByText('heatmap')).toBeInTheDocument()
    expect(screen.queryByText(/Weekly correlation/)).toBeNull()
  })
})
