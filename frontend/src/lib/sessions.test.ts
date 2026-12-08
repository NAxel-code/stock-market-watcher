import { describe, expect, it } from 'vitest'
import { localDate, sessionState, sgtDayPosition, sgtDaySegments } from './sessions'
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

const nyse = (date: string, startSgt: string, endSgt: string) =>
  day(date, [{ name: 'regular', start_local: '09:30', end_local: '16:00', start_sgt: startSgt, end_sgt: endSgt }])

const us: MarketProfile = {
  code: 'US',
  name: 'New York Stock Exchange',
  timezone: 'America/New_York',
  benchmark: { ticker: '^GSPC', name: 'S&P 500' },
  previous_day: nyse('2026-12-07', '2026-12-07T22:30:00+08:00', '2026-12-08T05:00:00+08:00'),
  today: nyse('2026-12-08', '2026-12-08T22:30:00+08:00', '2026-12-09T05:00:00+08:00'),
  next_7_days: [nyse('2026-12-09', '2026-12-09T22:30:00+08:00', '2026-12-10T05:00:00+08:00')],
}

describe('one SGT ruler (P6)', () => {
  it('cuts a US session at midnight SGT and takes the early hours from the previous day', () => {
    const at = new Date('2026-12-08T06:59:00Z') // 14:59 SGT Tuesday
    expect(sgtDaySegments(us, at)).toEqual([
      { start: 0, end: 5 / 24, lit: false },
      { start: 22.5 / 24, end: 1, lit: false },
    ])
  })

  it('lights only the session running now', () => {
    const at = new Date('2026-12-07T18:00:00Z') // 02:00 SGT Tuesday, inside Monday's NYSE session
    expect(sgtDaySegments(us, at).map((s) => s.lit)).toEqual([true, false])
    expect(sgtDaySegments(sgx, new Date('2026-12-08T02:00:00Z'))).toEqual([
      { start: 9 / 24, end: 12 / 24, lit: true },
      { start: 13 / 24, end: 17 / 24, lit: false },
    ])
  })

  it('places now on the SGT day whatever the browser time zone', () => {
    expect(sgtDayPosition(new Date('2026-12-08T04:00:00Z'))).toBeCloseTo(12 / 24) // 12:00 SGT
    expect(sgtDayPosition(new Date('2026-12-07T16:00:00Z'))).toBe(0) // midnight SGT
  })
})

