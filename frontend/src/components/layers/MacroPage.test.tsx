import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { MacroIntelligenceResponse } from '@/types/stock'

const fetchMacroIntelligence = vi.fn()
const fetchBatchQuotes = vi.fn()
vi.mock('@/lib/api', () => ({
  fetchMacroIntelligence: (...a: unknown[]) => fetchMacroIntelligence(...a),
  fetchBatchQuotes: (...a: unknown[]) => fetchBatchQuotes(...a),
}))

import { useUIStore } from '@/stores/useUIStore'
import { MacroPage } from './MacroPage'

const macro = (over: Partial<MacroIntelligenceResponse> = {}): MacroIntelligenceResponse => ({
  as_of: '2026-12-09T05:00:00+00:00',
  market: 'GLOBAL',
  central_banks: [],
  treasury: null,
  mas: null,
  inflation: [],
  fx: [
    { pair: 'USD/SGD', rate: 1.3412, change_percent: 0.12, as_of: '2026-12-09T04:59:00+00:00', source: 'Yahoo Finance', status: 'ok' },
    { pair: 'USD/IDR', rate: null, change_percent: null, as_of: null, source: 'Yahoo Finance', status: 'not_connected', reason: 'Yahoo sent no IDR quote' },
  ],
  commodities: [
    { ticker: 'BZ=F', name: 'Brent crude', name_id: 'Minyak Brent', unit: '$/bbl', price: 74.1, change_percent: 1.5,
      as_of: '2026-12-09T04:00:00+00:00', source: 'Yahoo Finance', status: 'ok' },
    { ticker: 'CL=F', name: 'WTI crude', name_id: 'Minyak WTI', unit: '$/bbl', price: null, change_percent: null,
      as_of: null, source: 'Yahoo Finance', status: 'not_connected', reason: 'Yahoo Finance sent no quote for this contract' },
  ],
  ...over,
})

function renderPage(layer: 'global' | 'sgx' = 'global') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MacroPage layer={layer} />
    </QueryClientProvider>
  )
}

describe('MacroPage (Stage 4, page 5)', () => {
  beforeEach(() => {
    fetchMacroIntelligence.mockReset()
    fetchBatchQuotes.mockReset()
    useUIStore.setState({ language: 'en' })
  })

  it('shows FX pairs from the FX service with their source, and a missing pair as not connected', async () => {
    fetchMacroIntelligence.mockResolvedValue(macro())
    renderPage()
    expect(await screen.findByText('USD/SGD')).toBeInTheDocument()
    expect(screen.getByText('1.3412')).toBeInTheDocument()
    expect(screen.getByText(/Yahoo sent no IDR quote/)).toBeInTheDocument()
    expect(screen.getAllByText(/Yahoo Finance ·/).length).toBeGreaterThan(0)
  })

  it('takes commodities from the API, not from typed-in tickers', async () => {
    fetchMacroIntelligence.mockResolvedValue(macro())
    renderPage()
    expect(await screen.findByText('Brent crude')).toBeInTheDocument()
    expect(screen.getByText(/sent no quote for this contract/)).toBeInTheDocument()
    expect(fetchBatchQuotes).not.toHaveBeenCalled()
  })

  it('says inflation is not connected when the API sent none', async () => {
    fetchMacroIntelligence.mockResolvedValue(macro())
    renderPage()
    expect(await screen.findByText(/World Bank sent no CPI figures/)).toBeInTheDocument()
  })

  it('says the yield curve is not connected on a tab that should have it', async () => {
    fetchMacroIntelligence.mockResolvedValue(macro())
    renderPage()
    expect(await screen.findByText(/US Treasury curve could not be fetched/)).toBeInTheDocument()
  })
})
