import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import type { MarketProfile, TradingDay } from '@/types/stock'

const day = (date: string, sessions: TradingDay['sessions']): TradingDay => ({
  date, is_trading_day: sessions.length > 0, holiday: null, early_close: false, sessions,
})
const session = (start: string, end: string) => ({ name: 's', start_local: '', end_local: '', start_sgt: start, end_sgt: end })

const profiles: MarketProfile[] = [
  {
    code: 'SGX', name: 'SGX', timezone: 'Asia/Singapore', benchmark: null,
    today: day('2026-12-08', [session('2026-12-08T09:00:00+08:00', '2026-12-08T12:00:00+08:00'), session('2026-12-08T13:00:00+08:00', '2026-12-08T17:00:00+08:00')]),
    next_7_days: [],
  },
  {
    code: 'US', name: 'NYSE', timezone: 'America/New_York', benchmark: null,
    previous_day: day('2026-12-07', [session('2026-12-07T22:30:00+08:00', '2026-12-08T05:00:00+08:00')]),
    today: day('2026-12-08', [session('2026-12-08T22:30:00+08:00', '2026-12-09T05:00:00+08:00')]),
    next_7_days: [],
  },
]

vi.mock('@/hooks/useMarketProfiles', () => ({ useMarketProfiles: () => profiles }))
vi.mock('@/components/features/SessionBar', () => ({ useNow: () => new Date('2026-12-08T06:59:00Z') })) // 14:59 SGT

import { SessionRuler } from './SessionRuler'

describe('SessionRuler (P6)', () => {
  it('draws every market on one SGT ruler, lit by state, with no Open/Closed words', () => {
    const { container } = render(<SessionRuler markets={['US', 'SGX', 'IDX']} />)
    const text = container.textContent ?? ''
    for (const word of ['Open', 'Closed', 'Buka', 'Tutup']) expect(text).not.toContain(word)
    expect(screen.getByRole('img', { name: 'SGX: in session now' })).toHaveAttribute('data-lit', 'true')
    expect(screen.getByRole('img', { name: 'US: not in session now' })).toHaveAttribute('data-lit', 'false')
    expect(screen.getAllByTestId('segment-US')).toHaveLength(2) // Monday's session after midnight, Tuesday's from 22:30
    expect(screen.queryAllByTestId('segment-IDX')).toHaveLength(0) // no profile yet: an empty track, not a guess
    const now = screen.getByTestId('ruler-now')
    expect(parseFloat(now.style.left)).toBeCloseTo(((14 * 60 + 59) / (24 * 60)) * 100, 1)
    expect(text).toContain('SGT')
  })
})
