import React from 'react'
import '@testing-library/jest-dom/vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { PortfolioPage } from './PortfolioPage'
import { analyzeCustomPortfolio, upsertPersistedHolding } from '@/lib/api'
import { useUIStore } from '@/stores/useUIStore'

const { mockAnalysis } = vi.hoisted(() => ({
  mockAnalysis: {
    base_currency: 'SGD',
    as_of: '2026-11-24T12:00:00Z',
    total_cost_base: 85000.0,
    total_value_base: 104500.0,
    unrealized_pnl_base: 19500.0,
    unrealized_pnl_percent: 22.94,
    total_stock_move_pnl_base: 16200.0,
    total_fx_move_pnl_base: 3300.0,
    total_fees_base: 42.0,
    holdings: [
      {
        holding: {
          id: '1',
          ticker: 'NVDA',
          company_name: 'NVIDIA Corporation',
          exchange: 'US',
          asset_type: 'EQUITY',
          shares: 100,
          lot_size: 1,
          cost_basis: 115.0,
          currency: 'USD',
          country: 'US',
          sector: 'Technology',
          fees: 0,
        },
        current_price: 145.0,
        current_value_native: 14500.0,
        current_value_base: 19517.0,
        cost_value_base: 15352.0,
        unrealized_pnl_base: 4165.0,
        unrealized_pnl_percent: 27.13,
        weight_percent: 18.68,
        stock_return_pct: 26.09,
        fx_return_pct: 0.82,
        stock_alpha_contribution_base: 4005.0,
        fx_contribution_base: 160.0,
        is_above_8pct_cap: true,
        is_above_12pct_trim: true,
      },
    ],
    allocation: {
      by_sector: { Technology: 100.0 },
      by_country: { US: 100.0 },
      by_currency: { USD: 100.0 },
    },
    risk: {
      portfolio_beta: 1.04,
      annualized_volatility: 14.8,
      max_drawdown: -9.4,
      sharpe_ratio: 1.65,
      position_cap_warnings: ['NVDA weight 18.7% exceeds 8% concentration cap'],
    },
    benchmark_comparison: {},
  },
}))

vi.mock('@/lib/api', () => ({
  ensureClientWorkspaceId: vi.fn().mockReturnValue('ws-test'),
  fetchPersistedHoldings: vi.fn().mockResolvedValue([
    {
      id: '1',
      ticker: 'NVDA',
      company_name: 'NVIDIA Corporation',
      exchange: 'US',
      asset_type: 'EQUITY',
      shares: 100,
      lot_size: 1,
      cost_basis: 115.0,
      currency: 'USD',
      country: 'US',
      sector: 'Technology',
      fees: 0,
    },
  ]),
  fetchDefaultPortfolio: vi.fn().mockResolvedValue([
    {
      id: '1',
      ticker: 'NVDA',
      company_name: 'NVIDIA Corporation',
      exchange: 'US',
      asset_type: 'EQUITY',
      shares: 100,
      lot_size: 1,
      cost_basis: 115.0,
      currency: 'USD',
      country: 'US',
      sector: 'Technology',
      fees: 0,
    },
  ]),
  upsertPersistedHolding: vi.fn(),
  deletePersistedHolding: vi.fn(),
  resetPersistedHoldings: vi.fn(),
  analyzeCustomPortfolio: vi.fn().mockResolvedValue(mockAnalysis),
}))

describe('PortfolioPage', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.mocked(analyzeCustomPortfolio).mockResolvedValue(mockAnalysis as never)
  })

  it('P9: a market tab is a filtered view: its holdings and its share, with whole-portfolio panels left to Global', async () => {
    vi.mocked(analyzeCustomPortfolio).mockResolvedValue(
      { ...mockAnalysis, market: 'US', market_value_base: 19517, market_weight_percent: 18.68 } as never
    )
    render(<PortfolioPage layer="us" />)
    await waitFor(() => expect(screen.getByText('18.7%', { selector: '[data-testid="market-share"]' })).toBeInTheDocument())
    expect(screen.getAllByText('NVDA').length).toBeGreaterThanOrEqual(1)
    for (const groupLevel of [/Position Caps & Risk Metrics/i, /Sleeves vs target/i, /TOTAL RETURN/, /Stock vs\. FX Contribution/i]) {
      expect(screen.queryByText(groupLevel)).toBeNull()
    }
    expect(screen.getByRole('link', { name: /whole portfolio on Global/i })).toHaveAttribute('href', '/global/portfolio')
  })

  it('asks for the analysis once per change: once on load, once more when the base currency changes', async () => {
    useUIStore.setState({ displayCurrency: 'USD' })
    vi.mocked(analyzeCustomPortfolio).mockClear()
    render(<PortfolioPage layer="global" />)
    await waitFor(() => expect(screen.getByText(/Position Caps & Risk Metrics/i)).toBeInTheDocument())
    await new Promise((r) => setTimeout(r, 50))
    expect(vi.mocked(analyzeCustomPortfolio)).toHaveBeenCalledTimes(1)

    act(() => useUIStore.setState({ displayCurrency: 'SGD' }))
    await waitFor(() => expect(vi.mocked(analyzeCustomPortfolio)).toHaveBeenCalledTimes(2))
    expect(vi.mocked(analyzeCustomPortfolio).mock.calls[1][1]).toBe('SGD')
  })

  it('analyses in the currency chosen while the holdings were still loading', async () => {
    useUIStore.setState({ displayCurrency: 'USD' })
    vi.mocked(analyzeCustomPortfolio).mockClear()
    render(<PortfolioPage layer="global" />)
    act(() => useUIStore.setState({ displayCurrency: 'SGD' }))
    await waitFor(() => expect(screen.getByText(/Position Caps & Risk Metrics/i)).toBeInTheDocument())
    await new Promise((r) => setTimeout(r, 50))
    const currencies = vi.mocked(analyzeCustomPortfolio).mock.calls.map((c) => c[1])
    expect(currencies).toEqual(['SGD'])
  })

  it('a slow answer for an older list does not replace the analysis of the newer one', async () => {
    useUIStore.setState({ displayCurrency: 'USD' })
    let answerInitial: (v: unknown) => void = () => {}
    const withKo = {
      ...mockAnalysis,
      holdings: [
        ...mockAnalysis.holdings,
        { ...mockAnalysis.holdings[0], holding: { ...mockAnalysis.holdings[0].holding, id: 'ko', ticker: 'KO', company_name: 'Coca-Cola Company' } },
      ],
    }
    vi.mocked(analyzeCustomPortfolio)
      .mockReset()
      .mockImplementationOnce(() => new Promise((resolve) => { answerInitial = resolve }) as never)
      .mockResolvedValue(withKo as never)

    vi.mocked(upsertPersistedHolding).mockResolvedValue(undefined as never)

    render(<PortfolioPage layer="global" />)
    await waitFor(() => expect(vi.mocked(analyzeCustomPortfolio)).toHaveBeenCalledTimes(1))

    fireEvent.click(screen.getByRole('button', { name: 'Add Position' }))
    fireEvent.change(screen.getByPlaceholderText('e.g. NVDA, D05.SI, BBCA.JK, CSPX.L'), { target: { value: 'KO' } })
    fireEvent.change(screen.getByPlaceholderText('e.g. NVIDIA Corporation'), { target: { value: 'Coca-Cola Company' } })
    fireEvent.change(screen.getByPlaceholderText('e.g. 100'), { target: { value: '3' } })
    fireEvent.change(screen.getByPlaceholderText('e.g. 115.00'), { target: { value: '60' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save Position' }))
    // The answer for the newer list (with KO) arrives first; the one for the initial list arrives last.
    await waitFor(() => expect(vi.mocked(analyzeCustomPortfolio)).toHaveBeenCalledTimes(2))
    await act(async () => answerInitial(mockAnalysis))
    await waitFor(() => expect(screen.getAllByText('Coca-Cola Company').length).toBeGreaterThan(0))
  })

  it('renders institutional portfolio metrics and attribution', async () => {
    render(<PortfolioPage layer="global" />)

    await waitFor(() => {
      expect(screen.getByText(/Multi-Currency Stock Watcher/i)).toBeInTheDocument()
      expect(screen.getAllByText('NVDA').length).toBeGreaterThanOrEqual(1)
      expect(screen.getAllByText(/Stock vs\. FX Split/i).length).toBeGreaterThanOrEqual(1)
      expect(screen.getByText(/Position Caps & Risk Metrics/i)).toBeInTheDocument()
      expect(screen.getByText(/NVDA weight 18.7% exceeds 8% concentration cap/i)).toBeInTheDocument()
    })
  })

  it('P4: shows no typed-in benchmark, performance line or sleeve figures', async () => {
    const { container } = render(<PortfolioPage layer="global" />)
    await waitFor(() => expect(screen.getByText(/Position Caps & Risk Metrics/i)).toBeInTheDocument())
    const text = container.textContent ?? ''
    for (const typedIn of ['+2.3 PTS', 'VWRA +6.1%', '24% / 50%', '61% / 20%', '−26 PTS']) {
      expect(text).not.toContain(typedIn)
    }
    // the mock sends no line, no sleeves and no 1Y returns: each gap says so
    expect(screen.getByText(/Benchmark 1Y: not connected/i)).toBeInTheDocument()
    expect(screen.getByText(/not every holding has a year of price history/i)).toBeInTheDocument()
    expect(screen.getByText(/the API sent no sleeves/i)).toBeInTheDocument()
  })

  it('P4: draws the line, the 1Y comparison, the sleeves and the stock/FX split from the API', async () => {
    vi.mocked(analyzeCustomPortfolio).mockResolvedValue({
      ...mockAnalysis,
      total_stock_move_pnl_base: -1200,
      total_stock_move_pnl_percent: -1.41,
      total_fx_move_pnl_percent: 3.88,
      benchmark_comparison: { portfolio_1y_return_pct: 12.5, vwra_all_world_1y_return_pct: 9.25 },
      performance: [
        { date: '2025-12-08', portfolio: 100, benchmark: 100 },
        { date: '2026-06-08', portfolio: 104, benchmark: 103 },
        { date: '2026-12-07', portfolio: 112.5, benchmark: 109.25 },
      ],
      performance_benchmark: 'VWRA.L',
      sleeves: [
        { key: 'core', name: 'Core (UCITS index ETFs)', target_percent: 50, weight_percent: 50, gap_points: 0, rebalance: false, tickers: ['VWRA.L'] },
        { key: 'conviction', name: 'Conviction (5-8 stocks)', target_percent: 20, weight_percent: 30, gap_points: 10, rebalance: true, tickers: ['NVDA'] },
        { key: 'trading_lab', name: 'Trading lab', target_percent: 5, weight_percent: 0, gap_points: -5, rebalance: false, tickers: [] },
      ],
    })
    const { container } = render(<PortfolioPage layer="global" />)
    await waitFor(() => expect(screen.getByText('Conviction (5-8 stocks)')).toBeInTheDocument())
    expect(screen.getByText('30% / 20%')).toBeInTheDocument()
    expect(screen.getByText(/\+10 PTS OVER · REBALANCE/)).toBeInTheDocument()
    expect(screen.getByText(/−5 PTS UNDER/)).toBeInTheDocument()
    expect(screen.getByText('No holdings yet')).toBeInTheDocument()
    expect(screen.getByText('1Y +12.50% · VWRA +9.25%')).toBeInTheDocument()
    expect(screen.getByText('-1.41%')).toBeInTheDocument()
    expect(screen.getByText('+3.88%')).toBeInTheDocument()
    expect(container.querySelectorAll('polyline')).toHaveLength(2)
    expect(screen.getByText(/PORTFOLIO \+12.50%/)).toBeInTheDocument()
  })

  it('P4: no timeframe switch or Group-model tab that does nothing', async () => {
    render(<PortfolioPage layer="global" />)
    await waitFor(() => expect(screen.getByText(/Position Caps & Risk Metrics/i)).toBeInTheDocument())
    for (const dead of ['1D', '1W', 'YTD', 'My portfolio']) expect(screen.queryByText(dead)).toBeNull()
  })

  it('P5: labels an untouched copy of the sample "Sample", not "Cloud Synced"', async () => {
    render(<PortfolioPage layer="global" />)
    await waitFor(() => expect(screen.getByText(/^Sample$/i)).toBeInTheDocument())
    expect(screen.queryByText(/Cloud Synced/i)).toBeNull()
  })
})
