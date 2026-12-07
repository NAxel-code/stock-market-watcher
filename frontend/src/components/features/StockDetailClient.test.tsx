import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('@/hooks/useStockData', () => ({
  useStockData: () => ({
    data: {
      ticker: 'BBCA.JK',
      company_name: 'Bank Central Asia',
      current_price: 5950,
      previous_close: 6000,
      change: -50,
      change_percent: -0.83,
      currency: 'IDR',
      is_idx: true,
    },
    isLoading: false,
    error: null,
  }),
}))
vi.mock('@/hooks/useStockHistory', () => ({ useStockHistory: () => ({ data: undefined }) }))
vi.mock('@/components/features/AnalysisDeskTab', () => ({
  AnalysisDeskTab: () => <div data-testid="desk-content">desk</div>,
}))
vi.mock('@/components/features/PriceChart', () => ({ PriceChart: () => <div data-testid="chart" /> }))
vi.mock('@/components/features/PriceAlertDialog', () => ({ PriceAlertDialog: () => null }))

import { useUIStore } from '@/stores/useUIStore'
import { StockDetailClient } from './StockDetailClient'

describe('StockDetailClient Technical Desk access', () => {
  beforeEach(() => {
    useUIStore.setState({ user: null, displayCurrency: 'NATIVE', language: 'en' })
  })

  it.each([
    ['guest', null],
    ['user', { id: 'u1', email: 'u@x.test', role: 'user' as const }],
    ['persisted user without role', { id: 'u2', email: 'old@x.test' }],
  ])('hides the desk for %s', (_label, user) => {
    useUIStore.setState({ user })
    render(<StockDetailClient ticker="BBCA.JK" />)
    expect(screen.queryByRole('button', { name: /Technical Desk/i })).toBeNull()
    expect(screen.queryByTestId('desk-content')).toBeNull()
    expect(screen.getByTestId('chart')).toBeInTheDocument()
  })

  it('shows the desk tab (selected by default) for admins', () => {
    useUIStore.setState({ user: { id: 'a1', email: 'admin@x.test', role: 'admin' } })
    render(<StockDetailClient ticker="BBCA.JK" />)
    expect(screen.getByRole('button', { name: /Technical Desk/i })).toBeInTheDocument()
    expect(screen.getByTestId('desk-content')).toBeInTheDocument()
  })

  it('no longer offers the IDX lot calculator', () => {
    useUIStore.setState({ user: { id: 'a1', email: 'admin@x.test', role: 'admin' } })
    render(<StockDetailClient ticker="BBCA.JK" />)
    expect(screen.queryByText(/Lot Calculator/i)).toBeNull()
  })
})

describe('StockDetailClient shows no typed-in company data (Stage 0)', () => {
  beforeEach(() => {
    useUIStore.setState({ user: null, displayCurrency: 'NATIVE', language: 'en' })
  })

  it('P1: no NVIDIA results, guidance, dividend, filings, news or next earnings on another stock', () => {
    const { container } = render(<StockDetailClient ticker="BBCA.JK" />)
    const text = container.textContent ?? ''
    for (const typedIn of ['NVIDIA', 'Nvidia', 'FY27', '8-K', '10-Q', '$115.8B', '$130.0B', '$0.25', 'Late Feb', 'Jensen', '453M']) {
      expect(text).not.toContain(typedIn)
    }
    expect(screen.getAllByText(/Not connected yet/i).length).toBeGreaterThan(0)
  })

  it('P2: no typed-in 52-week range when the API sends none', () => {
    const { container } = render(<StockDetailClient ticker="BBCA.JK" />)
    const text = container.textContent ?? ''
    for (const typedIn of ['124.5', '124,5', '243.37', '243,37', '31.5%', '31,5%']) {
      expect(text).not.toContain(typedIn)
    }
  })
})
