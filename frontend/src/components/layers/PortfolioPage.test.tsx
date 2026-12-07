import React from 'react'
import '@testing-library/jest-dom/vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { PortfolioPage } from './PortfolioPage'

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
    for (const typedIn of ['+2.3 PTS', 'VWRA +6.1%', 'Sleeves vs target', '24% / 50%', '61% / 20%', '−26 PTS']) {
      expect(text).not.toContain(typedIn)
    }
    expect(screen.getByText(/Benchmark and sleeves: not connected yet/i)).toBeInTheDocument()
  })

  it('P5: labels an untouched copy of the sample "Sample", not "Cloud Synced"', async () => {
    render(<PortfolioPage layer="global" />)
    await waitFor(() => expect(screen.getByText(/^Sample$/i)).toBeInTheDocument())
    expect(screen.queryByText(/Cloud Synced/i)).toBeNull()
  })
})
