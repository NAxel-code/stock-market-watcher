import { describe, it, expect } from 'vitest'
import { isSampleHoldings } from './portfolio-sample'
import type { PortfolioHoldingItem } from '@/types/stock'

const h = (ticker: string, shares: number, cost_basis: number, id = ticker): PortfolioHoldingItem =>
  ({ id, ticker, shares, cost_basis, company_name: ticker, exchange: 'US', asset_type: 'EQUITY', lot_size: 1, currency: 'USD' }) as PortfolioHoldingItem

const sample = [h('NVDA', 100, 115), h('D05.SI', 500, 34)]

describe('isSampleHoldings (P5)', () => {
  it('is true for an untouched copy of the sample, whatever the ids', () => {
    expect(isSampleHoldings([h('D05.SI', 500, 34, 'x'), h('NVDA', 100, 115, 'y')], sample)).toBe(true)
  })

  it.each([
    ['a holding added', [...sample, h('AAPL', 1, 200)]],
    ['a holding removed', [sample[0]]],
    ['shares changed', [h('NVDA', 101, 115), sample[1]]],
    ['cost changed', [h('NVDA', 100, 116), sample[1]]],
    ['empty', []],
  ])('is false with %s', (_label, holdings) => {
    expect(isSampleHoldings(holdings, sample)).toBe(false)
  })
})
