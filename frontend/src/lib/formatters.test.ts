import { describe, it, expect } from 'vitest'
import {
  bareTicker,
  formatConvertedPrice,
  formatCurrency,
  formatDay,
  formatEventTitle,
  formatStatementAmount,
  formatNumber,
  formatIndexPoints,
  getStockCurrency,
  formatPercent,
  formatVolume,
  formatMarketCap,
  calculateLotValue,
  calculateEstimatedFee,
  getIdxTickSize,
  snapToIdxTick,
  stepIdxPrice,
} from './formatters'

describe('formatters utility', () => {
  it('formats USD currency correctly', () => {
    expect(formatCurrency(150.25)).toBe('$150.25')
    expect(formatCurrency(0)).toBe('$0.00')
  })

  it('formats IDR currency correctly for Indonesian market', () => {
    expect(formatCurrency(6100, 'IDR')).toBe('Rp 6,100')
    expect(formatCurrency(-1234567.6, 'IDR')).toBe('-Rp 1,234,568')
  })

  it('S5: SGD keeps three decimals under S$1 (the SGX tick), two from S$1', () => {
    expect(formatCurrency(0.515, 'SGD')).toBe('S$0.515')
    expect(formatCurrency(0.005, 'SGD')).toBe('S$0.005')
    expect(formatCurrency(1.5, 'SGD')).toBe('S$1.50')
    expect(formatCurrency(0, 'SGD')).toBe('S$0.00')
  })

  it('S5: converted prices use the same rules, marked approximate', () => {
    expect(formatConvertedPrice(160800, 'IDR')).toBe('≈ Rp 160,800')
    expect(formatConvertedPrice(49.44, 'USD')).toBe('≈ $49.44')
    expect(formatConvertedPrice(66.5, 'SGD')).toBe('≈ S$66.50')
  })

  it('S5: plain numbers and bare tickers in event lists', () => {
    expect(formatNumber(16250.5, 0)).toBe('16,251')
    expect(formatNumber(1.23456, 4)).toBe('1.2346')
    expect(bareTicker('BBCA.JK')).toBe('BBCA')
    expect(bareTicker('D05.SI')).toBe('D05')
    expect(bareTicker('AAPL')).toBe('AAPL')
    expect(formatEventTitle({ event: 'BBCA.JK Earnings Release', ticker: 'BBCA.JK' })).toBe('BBCA Earnings Release')
    expect(formatEventTitle({ event: 'FOMC rate decision', ticker: null })).toBe('FOMC rate decision')
  })

  it('formats market index points without dollar or rupiah symbols', () => {
    expect(formatIndexPoints(7739.35)).toBe('7,739.35')
    expect(formatIndexPoints(5185.11)).toBe('5,185.11')
    expect(formatIndexPoints(26511.29)).toBe('26,511.29')
  })

  it('resolves stock currency correctly for US and IDX', () => {
    expect(getStockCurrency('BBCA.JK')).toBe('IDR')
    expect(getStockCurrency({ ticker: 'PGAS.JK' })).toBe('IDR')
    expect(getStockCurrency({ ticker: 'BBRI.JK', currency: 'IDR' })).toBe('IDR')
    expect(getStockCurrency('D05.SI')).toBe('SGD')
    expect(getStockCurrency({ ticker: 'D05.SI', currency: 'SGD' })).toBe('SGD')
    expect(getStockCurrency('AAPL')).toBe('USD')
    expect(getStockCurrency({ ticker: 'TSLA' })).toBe('USD')
    expect(getStockCurrency(null)).toBeNull()
  })

  it('S3: never guesses a currency from an unknown suffix (CSPX.L is USD, not GBP)', () => {
    expect(getStockCurrency('CSPX.L')).toBeNull()
    expect(getStockCurrency({ ticker: 'CSPX.L', currency: 'USD' })).toBe('USD')
    expect(formatCurrency(12.5, null)).toBe('12.50')
  })

  it('formats SGD currency correctly for Singapore market', () => {
    const formatted = formatCurrency(66.5, 'SGD')
    expect(formatted).toBe('S$66.50')
    expect(formatCurrency(-120.5, 'SGD')).toBe('-S$120.50')
  })

  it('formats percent changes with correct sign', () => {
    expect(formatPercent(2.5)).toBe('+2.50%')
    expect(formatPercent(-1.25)).toBe('-1.25%')
    expect(formatPercent(0)).toBe('+0.00%')
  })

  it('formats volume with abbreviations', () => {
    expect(formatVolume(1500000000)).toBe('1.5B')
    expect(formatVolume(25000000)).toBe('25.0M')
    expect(formatVolume(5000)).toBe('5.0K')
    expect(formatVolume(500)).toBe('500')
  })

  it('formats market cap', () => {
    expect(formatMarketCap(2.5e12)).toBe('$2.50T')
    expect(formatMarketCap(50e9)).toBe('$50.00B')
    expect(formatMarketCap(1.2e12, 'IDR')).toBe('Rp 1.20 T')
    expect(formatMarketCap(undefined)).toBe('N/A')
  })

  it('calculates Indonesian lot values (1 lot = 100 shares)', () => {
    expect(calculateLotValue(6000, 1)).toBe(600000)
    expect(calculateLotValue(6000, 10)).toBe(6000000)
  })

  it('calculates estimated brokerage fees accurately', () => {
    const buyFee = calculateEstimatedFee(1000000, 'buy')
    expect(buyFee).toBe(1500) // 0.15%

    const sellFee = calculateEstimatedFee(1000000, 'sell')
    expect(sellFee).toBe(2500) // 0.25%
  })

  it('calculates BEI Fraksi Harga tick sizes and snapping accurately', () => {
    // < 200 => tick 1
    expect(getIdxTickSize(50)).toBe(1)
    expect(getIdxTickSize(199)).toBe(1)
    // 200..499 => tick 2
    expect(getIdxTickSize(200)).toBe(2)
    expect(getIdxTickSize(450)).toBe(2)
    // 500..1999 => tick 5
    expect(getIdxTickSize(500)).toBe(5)
    expect(getIdxTickSize(1200)).toBe(5)
    // 2000..4999 => tick 10
    expect(getIdxTickSize(2000)).toBe(10)
    expect(getIdxTickSize(4970)).toBe(10)
    // >= 5000 => tick 25
    expect(getIdxTickSize(5000)).toBe(25)
    expect(getIdxTickSize(9000)).toBe(25)

    // Snapping
    expect(snapToIdxTick(4973)).toBe(4970)
    expect(snapToIdxTick(4977)).toBe(4980)
    expect(snapToIdxTick(5010)).toBe(5000)
    expect(snapToIdxTick(5015, true)).toBe(5025)

    // Stepping
    expect(stepIdxPrice(4980, 1)).toBe(4990)
    expect(stepIdxPrice(4990, 1)).toBe(5000)
    expect(stepIdxPrice(5000, 1)).toBe(5025)
    expect(stepIdxPrice(5000, -1)).toBe(4990)
  })
})

describe('P1 statement figures and days', () => {
  it('formats statement amounts in their reporting currency, signed, with no guessed symbol', () => {
    expect(formatStatementAmount(2.6e13, 'IDR')).toBe('Rp 26.00 T')
    expect(formatStatementAmount(5.84e9, 'SGD')).toBe('S$5.84B')
    expect(formatStatementAmount(-1.2e9, 'USD')).toBe('-$1.20B')
    expect(formatStatementAmount(3.4e9, 'EUR')).toBe('3.4B EUR')
    expect(formatStatementAmount(3.4e9, null)).toBe('3.4B')
    expect(formatStatementAmount(null, 'USD')).toBe('—')
  })

  it('reads an ISO day as a calendar day', () => {
    expect(formatDay('2027-02-10')).toBe('10 Feb 2027')
    expect(formatDay('not a date')).toBe('not a date')
  })
})
