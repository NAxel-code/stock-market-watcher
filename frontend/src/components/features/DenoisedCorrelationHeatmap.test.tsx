import React from 'react'
import '@testing-library/jest-dom/vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { DenoisedCorrelationHeatmap } from './DenoisedCorrelationHeatmap'

// Mock hook
vi.mock('@/hooks/useWatchlistCorrelation', () => ({
  useWatchlistCorrelation: vi.fn(),
}))

// Mock store
vi.mock('@/stores/useUIStore', () => ({
  useUIStore: vi.fn(() => ({
    watchlist: ['AAPL', 'NVDA', 'MSFT', 'AMZN', 'BBCA.JK', 'BBRI.JK'],
  })),
}))

import { useWatchlistCorrelation } from '@/hooks/useWatchlistCorrelation'

const mockCorrelationData = {
  tickers: ['AAPL', 'NVDA', 'BBCA.JK', 'BBRI.JK'],
  raw_correlation: [
    [1.0, 0.72, 0.15, 0.18],
    [0.72, 1.0, 0.12, 0.14],
    [0.15, 0.12, 1.0, 0.82],
    [0.18, 0.14, 0.82, 1.0],
  ],
  denoised_correlation: [
    [1.0, 0.65, 0.05, 0.08],
    [0.65, 1.0, 0.04, 0.06],
    [0.05, 0.04, 1.0, 0.78],
    [0.08, 0.06, 0.78, 1.0],
  ],
  lambda_plus: 2.41,
  signal_count: 2,
  noise_count: 2,
  frequency_used: 'weekly',
  is_mixed_timezone: true,
  interpretation: 'Weekly (Fri-aligned) returns used for mixed-timezone markets.',
}

describe('DenoisedCorrelationHeatmap component', () => {
  it('renders loading state when correlation is fetching', () => {
    vi.mocked(useWatchlistCorrelation).mockReturnValue({
      data: undefined,
      isLoading: true,
      isError: false,
      refetch: vi.fn(),
      isFetching: true,
    } as unknown as ReturnType<typeof useWatchlistCorrelation>)

    render(<DenoisedCorrelationHeatmap />)
    expect(screen.getByText(/Computing Marchenko-Pastur spectral decomposition/i)).toBeInTheDocument()
  })

  it('renders matrix with denoised correlation values and diagnostics', () => {
    vi.mocked(useWatchlistCorrelation).mockReturnValue({
      data: mockCorrelationData,
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
      isFetching: false,
    } as unknown as ReturnType<typeof useWatchlistCorrelation>)

    render(<DenoisedCorrelationHeatmap />)

    // Diagnostics
    expect(screen.getByText(/RMT Portfolio Correlation Matrix/i)).toBeInTheDocument()
    expect(screen.getByText(/Return Alignment/i)).toBeInTheDocument()
    expect(screen.getByText('weekly')).toBeInTheDocument()
    expect(screen.getByText(/2 Drivers/i)).toBeInTheDocument()
    expect(screen.getByText('2.41')).toBeInTheDocument()

    // Matrix headers
    expect(screen.getAllByText('AAPL').length).toBeGreaterThan(0)
    expect(screen.getAllByText('NVDA').length).toBeGreaterThan(0)

    // Cell value in raw mode (symmetric matrix has 2 cells with +0.72)
    expect(screen.getAllByText('+0.72').length).toBe(2)
  })

  it('switches between Denoised and Raw Empirical view', () => {
    vi.mocked(useWatchlistCorrelation).mockReturnValue({
      data: mockCorrelationData,
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
      isFetching: false,
    } as unknown as ReturnType<typeof useWatchlistCorrelation>)

    render(<DenoisedCorrelationHeatmap />)

    // In raw mode by default: +0.72 is present (2 symmetric cells), +0.65 is not
    expect(screen.getAllByText('+0.72').length).toBe(2)
    expect(screen.queryByText('+0.65')).not.toBeInTheDocument()

    // Click Denoised RMT toggle
    const denoisedBtn = screen.getByRole('button', { name: /Denoised/i })
    fireEvent.click(denoisedBtn)

    // In denoised mode: +0.65 is present (2 symmetric cells)
    expect(screen.getAllByText('+0.65').length).toBe(2)
  })

  it('allows collapsing and expanding the matrix', () => {
    vi.mocked(useWatchlistCorrelation).mockReturnValue({
      data: mockCorrelationData,
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
      isFetching: false,
    } as unknown as ReturnType<typeof useWatchlistCorrelation>)

    render(<DenoisedCorrelationHeatmap />)

    const collapseBtn = screen.getByRole('button', { name: /Collapse/i })
    fireEvent.click(collapseBtn)

    // Matrix should be collapsed
    expect(screen.queryByText(/Raw Empirical/i)).not.toBeInTheDocument()

    // Expand again
    const expandBtn = screen.getByRole('button', { name: /Expand Matrix/i })
    fireEvent.click(expandBtn)
    expect(screen.getByRole('button', { name: /Raw Empirical/i })).toBeInTheDocument()
  })

  it("P9: on a market tab offers only that market's universes", () => {
    vi.mocked(useWatchlistCorrelation).mockReturnValue({
      data: mockCorrelationData, isLoading: false, isError: false, refetch: vi.fn(), isFetching: false,
    } as unknown as ReturnType<typeof useWatchlistCorrelation>)

    const { unmount } = render(<DenoisedCorrelationHeatmap market="IDX" />)
    expect(screen.getByRole('button', { name: 'IDX Banks' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'US Tech' })).toBeNull()
    unmount()

    render(<DenoisedCorrelationHeatmap market="SGX" />)
    expect(screen.getByRole('button', { name: 'Active Watchlist' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /US Tech|IDX Banks/ })).toBeNull()
  })
})
