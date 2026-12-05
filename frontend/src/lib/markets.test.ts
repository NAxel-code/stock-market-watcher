import { describe, it, expect } from 'vitest'
import {
  getMarketLocalTime,
  getSessionWindows,
  getTickerMarket,
  isLayer,
  isLayerPage,
  layerApiParam,
  layerFromPathname,
  layerToMarket,
  marketCurrency,
  marketToLayer,
  tickerInLayer,
} from './markets'

describe('markets', () => {
  it('validates layers and pages', () => {
    expect(isLayer('idx')).toBe(true)
    expect(isLayer('IDX')).toBe(false)
    expect(isLayer('jp')).toBe(false)
    expect(isLayerPage('screener')).toBe(true)
    expect(isLayerPage('foo')).toBe(false)
  })

  it.each([
    ['BBCA.JK', 'IDX'],
    ['bbri.jk', 'IDX'],
    ['D05.SI', 'SGX'],
    ['NVDA', 'US'],
    ['BRK-B', 'US'],
    ['^JKSE', 'IDX'],
    ['^STI', 'SGX'],
    ['^GSPC', 'US'],
    ['CSPX.L', null],
    ['USDIDR=X', null],
    ['GC=F', null],
  ])('getTickerMarket(%s) = %s', (ticker, market) => {
    expect(getTickerMarket(ticker)).toBe(market)
  })

  it('maps layers and markets both ways', () => {
    expect(layerToMarket('global')).toBeNull()
    expect(layerToMarket('sgx')).toBe('SGX')
    expect(marketToLayer('IDX')).toBe('idx')
    expect(layerApiParam('global')).toBe('GLOBAL')
    expect(layerApiParam('us')).toBe('US')
    expect(marketCurrency('IDX')).toBe('IDR')
    expect(marketCurrency('SGX')).toBe('SGD')
  })

  it('filters tickers per layer; global keeps everything', () => {
    expect(tickerInLayer('BBCA.JK', 'idx')).toBe(true)
    expect(tickerInLayer('BBCA.JK', 'us')).toBe(false)
    expect(tickerInLayer('CSPX.L', 'global')).toBe(true)
    expect(tickerInLayer('CSPX.L', 'us')).toBe(false)
  })

  it('reads the layer from a pathname', () => {
    expect(layerFromPathname('/idx/screener')).toEqual({ layer: 'idx', page: 'screener' })
    expect(layerFromPathname('/global')).toEqual({ layer: 'global', page: null })
    expect(layerFromPathname('/stocks/BBCA.JK')).toEqual({ layer: null, page: null })
    expect(layerFromPathname('/us/unknown')).toEqual({ layer: 'us', page: null })
  })

  it('has exchange session windows matching the backend rules', () => {
    expect(getSessionWindows('US', 1)).toEqual([{ start: 570, end: 960 }])
    expect(getSessionWindows('SGX', 3)).toEqual([{ start: 540, end: 720 }, { start: 780, end: 1020 }])
    expect(getSessionWindows('IDX', 2)).toEqual([{ start: 540, end: 720 }, { start: 810, end: 949 }])
    expect(getSessionWindows('IDX', 5)).toEqual([{ start: 540, end: 690 }, { start: 840, end: 949 }])
    expect(getSessionWindows('US', 0)).toEqual([])
    expect(getSessionWindows('IDX', 6)).toEqual([])
  })

  it('converts a UTC instant to the market local weekday and minutes', () => {
    // 2026-12-04T02:30:00Z = Fri 09:30 WIB, Fri 10:30 SGT, Thu 21:30 New York
    const now = new Date('2026-12-04T02:30:00Z')
    expect(getMarketLocalTime('IDX', now)).toEqual({ weekday: 5, minutes: 570 })
    expect(getMarketLocalTime('SGX', now)).toEqual({ weekday: 5, minutes: 630 })
    expect(getMarketLocalTime('US', now)).toEqual({ weekday: 4, minutes: 1290 })
  })
})
