import { describe, expect, it } from 'vitest'
import { listingOf, type Registry } from './instruments'

const registry: Registry = {
  'VWRA.L': {
    ticker: 'VWRA.L', name: 'Vanguard FTSE All-World', market: 'LSE', currency: 'USD', type: 'etf',
    lot_size: 1, tick_rule: null, sector: 'Fund', isin: null, cik: null,
  },
}

describe('listingOf (S3)', () => {
  it('takes market and currency from the registry: VWRA.L is an LSE line quoted in USD, not GBP', () => {
    expect(listingOf('vwra.l', registry)).toEqual({ market: 'LSE', currency: 'USD' })
  })

  it('places unregistered tickers only by the exchange codes the API covers', () => {
    expect(listingOf('GOTO.JK', registry)).toEqual({ market: 'IDX', currency: 'IDR' })
    expect(listingOf('ES3.SI', registry)).toEqual({ market: 'SGX', currency: 'SGD' })
    expect(listingOf('AAPL', registry)).toEqual({ market: 'US', currency: 'USD' })
  })

  it('returns null rather than guess for other exchanges, FX, futures and unregistered indexes', () => {
    for (const t of ['CSPX.L', '7203.T', 'USDIDR=X', 'GC=F', '^JKLQ45']) expect(listingOf(t, registry)).toBeNull()
  })
})
