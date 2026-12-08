import { describe, it, expect, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import type { LayerStockRow } from '@/types/stock'

const row = (ticker: string, market_cap: number | null, distance_from_52w_high: number | null = -5): LayerStockRow => ({
  ticker, name: ticker, market: 'SGX', sector: 'Financials', currency: 'SGD', price: 10,
  change_percent: 1, market_cap, distance_from_52w_high, fifty_two_week_position: 0.5,
})

const rows = [row('D05.SI', 120e9), row('O39.SI', 60e9), row('U11.SI', 30e9, null), row('NOCAP.SI', null)]
vi.mock('@/hooks/useLayerData', () => ({
  useScreener: () => ({ data: { rows, universe_size: rows.length }, isLoading: false, isError: false, refetch: vi.fn() }),
}))

import { useUIStore } from '@/stores/useUIStore'
import { MapPage } from './MapPage'

const area = (el: HTMLElement) => {
  const s = (el.parentElement as HTMLElement).style
  return parseFloat(s.width) * parseFloat(s.height)
}

describe('MapPage (P7)', () => {
  beforeEach(() => useUIStore.setState({ language: 'en' }))

  it('sizes tiles by market cap', () => {
    render(<MapPage layer="sgx" />)
    const big = area(screen.getByTestId('tile-D05.SI'))
    expect(big / area(screen.getByTestId('tile-O39.SI'))).toBeCloseTo(2, 6)
    expect(big / area(screen.getByTestId('tile-U11.SI'))).toBeCloseTo(4, 6)
  })

  it('lists a name without a market cap under the map instead of guessing its size', () => {
    render(<MapPage layer="sgx" />)
    expect(screen.queryByTestId('tile-NOCAP.SI')).toBeNull()
    expect(screen.getByTestId('unsized-NOCAP.SI')).toBeInTheDocument()
    expect(screen.getByText(/No market cap from the source/)).toBeInTheDocument()
  })

  it('shows a missing distance from high as a dash, not 0%', () => {
    render(<MapPage layer="sgx" />)
    fireEvent.click(screen.getByRole('button', { name: 'From high' }))
    expect(screen.getByTestId('tile-U11.SI')).toHaveAccessibleName('U11.SI —')
    expect(screen.getByTestId('tile-D05.SI')).toHaveAccessibleName('D05.SI -5.00%')
  })
})
