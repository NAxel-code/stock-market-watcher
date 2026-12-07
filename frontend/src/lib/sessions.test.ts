import { describe, expect, it } from 'vitest'
import { localDate, sessionState } from './sessions'
import type { MarketProfile, TradingDay } from '@/types/stock'

const day = (date: string, sessions: TradingDay['sessions'], holiday: string | null = null): TradingDay => ({
  date, is_trading_day: sessions.length > 0, holiday, early_close: false, sessions,
})

const sgx: MarketProfile = {
  code: 'SGX',
  name: 'Singapore Exchange',
  timezone: 'Asia/Singapore',
  benchmark: { ticker: '^STI', name: 'Straits Times Index' },
  today: day('2026-12-08', [
    { name: 'morning', start_local: '09:00', end_local: '12:00', start_sgt: '2026-12-08T09:00:00+08:00', end_sgt: '2026-12-08T12:00:00+08:00' },
    { name: 'afternoon', start_local: '13:00', end_local: '17:00', start_sgt: '2026-12-08T13:00:00+08:00', end_sgt: '2026-12-08T17:00:00+08:00' },
  ]),
  next_7_days: [day('2026-12-09', []), day('2026-12-25', [], 'Christmas Day')],
}

describe('sessionState (S2)', () => {
  it('is open only inside a session the API sent', () => {
    expect(sessionState(sgx, new Date('2026-12-08T02:00:00Z')).open).toBe(true) // 10:00 SGT
    expect(sessionState(sgx, new Date('2026-12-08T04:30:00Z')).open).toBe(false) // 12:30 SGT, lunch break
  })

  it('draws the local day from the API, holidays included', () => {
    const s = sessionState(sgx, new Date('2026-12-08T02:00:00Z'))
    expect(s.windows).toEqual([{ start: 540, end: 720 }, { start: 780, end: 1020 }])
    const xmas = sessionState(sgx, new Date('2026-12-25T02:00:00Z'))
    expect(xmas.open).toBe(false)
    expect(xmas.day?.holiday).toBe('Christmas Day')
    expect(xmas.windows).toEqual([])
  })

  it('reads the local date in the exchange time zone', () => {
    expect(localDate('America/New_York', new Date('2026-12-08T02:00:00Z'))).toBe('2026-12-07')
  })
})
