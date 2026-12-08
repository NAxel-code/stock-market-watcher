import { describe, expect, it } from 'vitest'
import { ratesFromSnapshot } from './useFXRates'
import type { FXSnapshot } from '@/types/stock'

const pair = (p: string, rate: number | null, status: 'ok' | 'not_connected') => ({
  pair: p, from_currency: p.slice(0, 3), to_currency: p.slice(4), rate, change: null, change_percent: null,
  as_of: null, status, reason: status === 'ok' ? null : 'Yahoo did not answer',
})

describe('ratesFromSnapshot (S1)', () => {
  it('keeps connected pairs and leaves out the rest', () => {
    const snap: FXSnapshot = {
      base: 'USD', source: 'Yahoo Finance', as_of: null,
      pairs: [pair('USD/SGD', 1.29, 'ok'), pair('USD/IDR', null, 'not_connected')],
    }
    expect(ratesFromSnapshot(snap)).toEqual({ 'USD/SGD': 1.29 })
  })
})
