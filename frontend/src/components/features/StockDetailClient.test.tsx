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
const companyData = vi.hoisted(() => ({
  results: { data: undefined as unknown, isError: false },
  news: { data: undefined as unknown, isError: false },
  filings: { data: undefined as unknown, isError: false },
}))
vi.mock('@/hooks/useCompanyData', () => ({
  useStockResults: () => companyData.results,
  useStockNews: () => companyData.news,
  useStockFilings: () => companyData.filings,
}))
const notConnected = (reason: string) => ({
  data: { ticker: 'BBCA.JK', status: 'not_connected', source: 'none', as_of: '2026-12-08T00:00:00Z', reason, items: [] },
  isError: false,
})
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
    companyData.results = notConnected('Yahoo Finance has no quarterly statement for BBCA.JK')
    companyData.news = notConnected('No recent headlines found for BBCA.JK')
    companyData.filings = notConnected('No filings source for IDX listings yet: waiting on a data vendor decision')
  })

  it('P1: no NVIDIA results, guidance, dividend, filings, news or next earnings on another stock', () => {
    const { container } = render(<StockDetailClient ticker="BBCA.JK" />)
    const text = container.textContent ?? ''
    for (const typedIn of ['NVIDIA', 'Nvidia', 'FY27', '8-K', '10-Q', '$115.8B', '$130.0B', '$0.25', 'Late Feb', 'Jensen', '453M']) {
      expect(text).not.toContain(typedIn)
    }
    expect(screen.getAllByText(/Not connected/i).length).toBeGreaterThan(0)
  })

  it('P2: no typed-in 52-week range when the API sends none', () => {
    const { container } = render(<StockDetailClient ticker="BBCA.JK" />)
    const text = container.textContent ?? ''
    for (const typedIn of ['124.5', '124,5', '243.37', '243,37', '31.5%', '31,5%']) {
      expect(text).not.toContain(typedIn)
    }
  })
})

describe('P1: company blocks come from the API for this ticker', () => {
  beforeEach(() => {
    useUIStore.setState({ user: null, displayCurrency: 'NATIVE', language: 'en' })
    companyData.results = {
      data: {
        ticker: 'BBCA.JK', status: 'ok', source: 'Yahoo Finance', as_of: '2026-12-08T00:00:00Z', currency: 'IDR',
        next_earnings: '2027-01-22', next_ex_dividend: null,
        items: [{ period_end: '2026-09-30', revenue: 2.6e13, net_income: 1.4e13, eps_diluted: 101.5 }],
      },
      isError: false,
    }
    companyData.news = {
      data: {
        ticker: 'BBCA.JK', status: 'ok', source: 'Google News (company name search)', as_of: '2026-12-08T00:00:00Z',
        items: [{ title: 'Bank Central Asia posts record profit', link: 'https://x/1', source: 'Google News', published_display: '05 Dec · 09:00 SGT' }],
      },
      isError: false,
    }
    companyData.filings = notConnected('No filings source for IDX listings yet: waiting on a data vendor decision')
  })

  it('shows the quarter in the reporting currency, the next earnings date, the headline and each gap with its reason', () => {
    render(<StockDetailClient ticker="BBCA.JK" />)
    expect(screen.getByText('Rp 26.00 T')).toBeInTheDocument()
    expect(screen.getByText('Rp 102')).toBeInTheDocument()
    expect(screen.getByText('22 Jan 2027')).toBeInTheDocument()
    expect(screen.getByText('Yahoo Finance estimate')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Bank Central Asia posts record profit' })).toHaveAttribute('href', 'https://x/1')
    expect(screen.getByText(/waiting on a data vendor decision/)).toBeInTheDocument()
    expect(screen.getByText(/no guidance source has been chosen/)).toBeInTheDocument()
    expect(screen.getByText('No upcoming date')).toBeInTheDocument()
  })

  it('leaves out the EPS column when the source sends no EPS', () => {
    const results = companyData.results.data as { items: { eps_diluted: number | null }[] }
    companyData.results = { data: { ...results, items: results.items.map((q) => ({ ...q, eps_diluted: null })) }, isError: false }
    render(<StockDetailClient ticker="BBCA.JK" />)
    expect(screen.getByText('Rp 26.00 T')).toBeInTheDocument()
    expect(screen.queryByText('Diluted EPS')).toBeNull()
  })

  it('says the block is not connected when the API does not answer', () => {
    companyData.news = { data: undefined, isError: true }
    render(<StockDetailClient ticker="BBCA.JK" />)
    expect(screen.getByText(/The API did not answer/)).toBeInTheDocument()
  })
})

describe('P3: the stock page stays in the listing currency', () => {
  beforeEach(() => {
    companyData.results = notConnected('n/a')
    companyData.news = notConnected('n/a')
    companyData.filings = notConnected('n/a')
  })

  it('shows BBCA in rupiah even when the totals currency is SGD and a rate is known', () => {
    useUIStore.setState({ user: null, displayCurrency: 'SGD', fxRates: { 'USD/IDR': 16000, 'USD/SGD': 1.3 }, language: 'en' })
    const { container } = render(<StockDetailClient ticker="BBCA.JK" />)
    const text = container.textContent ?? ''
    expect(text).toContain('Rp 5,950')
    expect(text).not.toContain('S$')
    expect(text).not.toContain('≈')
  })
})

describe('P8: the stock page shows the price once', () => {
  beforeEach(() => {
    useUIStore.setState({ user: null, displayCurrency: 'NATIVE', language: 'en' })
    companyData.results = notConnected('n/a')
    companyData.news = notConnected('n/a')
    companyData.filings = notConnected('n/a')
  })

  it('has one last price, with the previous close beside it', () => {
    const { container } = render(<StockDetailClient ticker="BBCA.JK" />)
    const text = container.textContent ?? ''
    expect(text.split('Rp 5,950').length - 1).toBe(1)
    expect(text).toContain('Prev close Rp 6,000')
    expect(screen.queryByText('LAST')).toBeNull()
  })
})
