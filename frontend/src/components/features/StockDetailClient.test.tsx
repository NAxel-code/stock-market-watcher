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
