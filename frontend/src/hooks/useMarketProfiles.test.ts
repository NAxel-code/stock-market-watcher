import { describe, expect, it } from 'vitest'
import { quoteRefreshInterval } from './useMarketProfiles'
import type { MarketProfile } from '@/types/stock'

const sgx: MarketProfile = {
  code: 'SGX',
  name: 'Singapore Exchange',
  timezone: 'Asia/Singapore',
  benchmark: { ticker: '^STI', name: 'Straits Times Index' },
  today: {
    date: '2026-12-08', is_trading_day: true, holiday: null, early_close: false,
    sessions: [{ name: 'day', start_local: '09:00', end_local: '17:00', start_sgt: '2026-12-08T09:00:00+08:00', end_sgt: '2026-12-08T17:00:00+08:00' }],
  },
  next_7_days: [],
}
const tenAmSgt = new Date('2026-12-08T02:00:00Z')

describe('quoteRefreshInterval (S2: no typed-in NYSE hours)', () => {
  it('refreshes every minute while the ticker\'s own market is in session', () => {
    expect(quoteRefreshInterval(['D05.SI'], [sgx], tenAmSgt)).toBe(60_000)
  })

  it('slows to 15 minutes when the ticker\'s market is closed, whatever other markets do', () => {
    expect(quoteRefreshInterval(['AAPL'], [sgx], tenAmSgt)).toBe(15 * 60_000)
    expect(quoteRefreshInterval(['D05.SI'], [sgx], new Date('2026-12-08T12:00:00Z'))).toBe(15 * 60_000)
  })

  it('refreshes every minute until the API has sent the sessions', () => {
    expect(quoteRefreshInterval(['AAPL'], null, tenAmSgt)).toBe(60_000)
  })
})
