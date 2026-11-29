import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import {
  formatCurrency,
  getBrokerFeeRate,
  isIdxTicker,
  isSgxTicker,
  roundBrokerFee,
} from '@/lib/formatters'
import { fetchPersistedPaperState, resetPersistedPaperState, savePersistedPaperState } from '@/lib/api'

export type PaperCurrency = 'IDR' | 'USD' | 'SGD'

export interface PaperPosition {
  id: string
  ticker: string
  companyName?: string
  side: 'BUY' | 'SELL'
  shares: number
  lots?: number
  entryPrice: number
  currentPrice: number
  takeProfit?: number
  stopLoss?: number
  currency: PaperCurrency
  feePaid: number
  openedAt: string
}

export interface PaperTradeHistory {
  id: string
  ticker: string
  side: 'BUY' | 'SELL'
  shares: number
  lots?: number
  entryPrice: number
  exitPrice: number
  currency: PaperCurrency
  realizedPnl: number
  realizedPnlPercent: number
  feePaid: number
  openedAt: string
  closedAt: string
}

interface PaperTradingState {
  cashBalanceIDR: number
  cashBalanceUSD: number
  cashBalanceSGD: number
  positions: PaperPosition[]
  history: PaperTradeHistory[]

  openPosition: (params: {
    ticker: string
    companyName?: string
    side: 'BUY' | 'SELL'
    shares: number
    lots?: number
    entryPrice: number
    currentPrice: number
    takeProfit?: number
    stopLoss?: number
    currency?: PaperCurrency
  }) => { success: boolean; message: string; positionId?: string }

  closePosition: (positionId: string, exitPrice?: number) => { success: boolean; message: string; pnl?: number }

  updatePositionBrackets: (positionId: string, takeProfit?: number, stopLoss?: number) => void

  updateCurrentPrice: (ticker: string, currentPrice: number) => void

  resetAccount: () => void

  getPositionForTicker: (ticker: string) => PaperPosition | undefined

  syncWithCloud: () => Promise<void>
}

const INITIAL_CASH_IDR = 100_000_000 // Rp 100 Juta
const INITIAL_CASH_USD = 10_000 // $10,000
const INITIAL_CASH_SGD = 10_000 // S$10,000

function _resolvePaperCurrency(symbol: string, explicit?: PaperCurrency): PaperCurrency {
  if (explicit) return explicit
  if (isIdxTicker(symbol)) return 'IDR'
  if (isSgxTicker(symbol)) return 'SGD'
  return 'USD'
}

function _balanceKey(curr: PaperCurrency): 'cashBalanceIDR' | 'cashBalanceSGD' | 'cashBalanceUSD' {
  if (curr === 'IDR') return 'cashBalanceIDR'
  if (curr === 'SGD') return 'cashBalanceSGD'
  return 'cashBalanceUSD'
}

function _pushPaperToCloud(state: Pick<PaperTradingState, 'cashBalanceUSD' | 'positions' | 'history'>) {
  if (typeof window === 'undefined') return
  void savePersistedPaperState({
    cash_balance_usd: state.cashBalanceUSD,
    initial_capital_usd: INITIAL_CASH_USD,
    positions: state.positions.map((p) => ({
      id: p.id,
      ticker: p.ticker,
      side: p.side === 'BUY' ? 'LONG' : 'SHORT',
      shares: p.shares,
      entry_price: p.entryPrice,
      current_price: p.currentPrice,
      currency: p.currency,
      take_profit: p.takeProfit ?? null,
      stop_loss: p.stopLoss ?? null,
      opened_at: p.openedAt,
    })),
    trades: state.history.map((h) => ({
      id: h.id,
      ticker: h.ticker,
      side: h.side,
      shares: h.shares,
      price: h.exitPrice,
      currency: h.currency,
      fee: h.feePaid,
      realized_pnl: h.realizedPnl,
      executed_at: h.closedAt,
    })),
  }).catch(() => {})
}

export const usePaperTradingStore = create<PaperTradingState>()(
  persist(
    (set, get) => ({
      cashBalanceIDR: INITIAL_CASH_IDR,
      cashBalanceUSD: INITIAL_CASH_USD,
      cashBalanceSGD: INITIAL_CASH_SGD,
      positions: [],
      history: [],

      openPosition: (params) => {
        const symbol = params.ticker.toUpperCase()
        const currency = _resolvePaperCurrency(symbol, params.currency)
        const balKey = _balanceKey(currency)
        const currentBalance = get()[balKey] ?? 0

        // If user is placing a SELL order and already has an open LONG position
        if (params.side === 'SELL') {
          const existingLong = get().positions.find(
            (p) => p.ticker.toUpperCase() === symbol && p.side === 'BUY'
          )

          if (existingLong) {
            if (params.shares >= existingLong.shares) {
              return get().closePosition(existingLong.id, params.entryPrice)
            }

            const soldShares = params.shares
            const grossExitValue = params.entryPrice * soldShares
            const exitRate = getBrokerFeeRate(symbol, existingLong.currency, 'SELL')
            const exitFee = roundBrokerFee(grossExitValue * exitRate, existingLong.currency)
            const netExitProceeds = grossExitValue - exitFee

            const grossEntryValue = existingLong.entryPrice * soldShares
            const proRataEntryFee = roundBrokerFee(
              existingLong.feePaid * (soldShares / existingLong.shares),
              existingLong.currency
            )
            const totalFees = roundBrokerFee(proRataEntryFee + exitFee, existingLong.currency)

            const realizedPnl = (grossExitValue - grossEntryValue) - totalFees
            const realizedPnlPercent = grossEntryValue > 0 ? (realizedPnl / grossEntryValue) * 100 : 0

            const remainingShares = existingLong.shares - soldShares
            const remainingLots = existingLong.lots
              ? Math.max(1, existingLong.lots - (params.lots || Math.round(soldShares / 100)))
              : undefined

            const historyRecord: PaperTradeHistory = {
              id: `hist_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`,
              ticker: symbol,
              side: 'BUY',
              shares: soldShares,
              lots: params.lots,
              entryPrice: existingLong.entryPrice,
              exitPrice: params.entryPrice,
              currency: existingLong.currency,
              realizedPnl,
              realizedPnlPercent,
              feePaid: totalFees,
              openedAt: existingLong.openedAt,
              closedAt: new Date().toISOString(),
            }

            const posBalKey = _balanceKey(existingLong.currency)
            set((s) => ({
              [posBalKey]: (s[posBalKey] ?? 0) + netExitProceeds,
              positions: s.positions.map((p) =>
                p.id === existingLong.id
                  ? {
                      ...p,
                      shares: remainingShares,
                      lots: remainingLots,
                      feePaid: Math.max(0, roundBrokerFee(p.feePaid - proRataEntryFee, existingLong.currency)),
                    }
                  : p
              ),
              history: [historyRecord, ...s.history],
            }))

            _pushPaperToCloud(get())

            return {
              success: true,
              message: `Partially sold ${soldShares.toLocaleString()} shares of ${symbol}. Realized P&L: ${realizedPnl >= 0 ? '+' : ''}${formatCurrency(realizedPnl, existingLong.currency)}`,
            }
          }
        }

        // Opening a new position (BUY or short SELL)
        const grossValue = params.entryPrice * params.shares
        const feeRate = getBrokerFeeRate(symbol, currency, params.side)
        const fee = roundBrokerFee(grossValue * feeRate, currency)
        const totalCapitalRequired = grossValue + fee

        if (currentBalance < totalCapitalRequired) {
          return {
            success: false,
            message: `Insufficient virtual cash. Required: ${formatCurrency(totalCapitalRequired, currency)}, Available: ${formatCurrency(currentBalance, currency)}`,
          }
        }

        const newPosition: PaperPosition = {
          id: `pos_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`,
          ticker: symbol,
          companyName: params.companyName,
          side: params.side,
          shares: params.shares,
          lots: params.lots,
          entryPrice: params.entryPrice,
          currentPrice: params.currentPrice || params.entryPrice,
          takeProfit: params.takeProfit,
          stopLoss: params.stopLoss,
          currency,
          feePaid: fee,
          openedAt: new Date().toISOString(),
        }

        set((state) => ({
          [balKey]: (state[balKey] ?? 0) - totalCapitalRequired,
          positions: [newPosition, ...state.positions],
        }))

        _pushPaperToCloud(get())

        return {
          success: true,
          message: `Simulated ${params.side} order executed for ${symbol}`,
          positionId: newPosition.id,
        }
      },

      closePosition: (positionId, exitPriceOverride) => {
        const state = get()
        const position = state.positions.find((p) => p.id === positionId)

        if (!position) {
          return { success: false, message: 'Position not found' }
        }

        const exitPrice = exitPriceOverride !== undefined ? exitPriceOverride : position.currentPrice
        const balKey = _balanceKey(position.currency)

        const grossExitValue = exitPrice * position.shares
        const exitSide = position.side === 'BUY' ? 'SELL' : 'BUY'
        const exitFeeRate = getBrokerFeeRate(position.ticker, position.currency, exitSide)
        const exitFee = roundBrokerFee(grossExitValue * exitFeeRate, position.currency)
        const netExitProceeds = grossExitValue - exitFee

        const grossEntryValue = position.entryPrice * position.shares
        const totalFees = roundBrokerFee(position.feePaid + exitFee, position.currency)

        const realizedPnl =
          position.side === 'BUY'
            ? grossExitValue - grossEntryValue - totalFees
            : grossEntryValue - grossExitValue - totalFees

        const realizedPnlPercent = grossEntryValue > 0 ? (realizedPnl / grossEntryValue) * 100 : 0

        const cashCredit =
          position.side === 'BUY'
            ? netExitProceeds
            : grossEntryValue + position.feePaid + realizedPnl

        const historyRecord: PaperTradeHistory = {
          id: `hist_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`,
          ticker: position.ticker,
          side: position.side,
          shares: position.shares,
          lots: position.lots,
          entryPrice: position.entryPrice,
          exitPrice,
          currency: position.currency,
          realizedPnl,
          realizedPnlPercent,
          feePaid: totalFees,
          openedAt: position.openedAt,
          closedAt: new Date().toISOString(),
        }

        set((s) => ({
          [balKey]: Math.max(0, (s[balKey] ?? 0) + cashCredit),
          positions: s.positions.filter((p) => p.id !== positionId),
          history: [historyRecord, ...s.history],
        }))

        _pushPaperToCloud(get())

        return {
          success: true,
          message: `Position closed at ${formatCurrency(exitPrice, position.currency)}. Realized P&L: ${realizedPnl >= 0 ? '+' : ''}${formatCurrency(realizedPnl, position.currency)}`,
          pnl: realizedPnl,
        }
      },

      updatePositionBrackets: (positionId, takeProfit, stopLoss) => {
        set((state) => ({
          positions: state.positions.map((p) =>
            p.id === positionId ? { ...p, takeProfit, stopLoss } : p
          ),
        }))
        _pushPaperToCloud(get())
      },

      updateCurrentPrice: (ticker, currentPrice) => {
        if (!currentPrice || currentPrice <= 0) return
        set((state) => ({
          positions: state.positions.map((p) =>
            p.ticker.toUpperCase() === ticker.toUpperCase()
              ? { ...p, currentPrice }
              : p
          ),
        }))
      },

      resetAccount: () => {
        set({
          cashBalanceIDR: INITIAL_CASH_IDR,
          cashBalanceUSD: INITIAL_CASH_USD,
          cashBalanceSGD: INITIAL_CASH_SGD,
          positions: [],
          history: [],
        })
        if (typeof window !== 'undefined') {
          void resetPersistedPaperState().catch(() => {})
        }
      },

      getPositionForTicker: (ticker) => {
        const symbol = ticker.toUpperCase()
        return get().positions.find((p) => p.ticker.toUpperCase() === symbol)
      },

      syncWithCloud: async () => {
        try {
          const remote = await fetchPersistedPaperState()
          if (remote && (remote.positions.length > 0 || remote.trades.length > 0)) {
            set({
              cashBalanceUSD: remote.cash_balance_usd,
              positions: remote.positions.map((p) => ({
                id: p.id,
                ticker: p.ticker,
                side: p.side === 'LONG' ? 'BUY' : 'SELL',
                shares: p.shares,
                entryPrice: p.entry_price,
                currentPrice: p.current_price,
                currency: p.currency === 'IDR' ? 'IDR' : p.currency === 'SGD' ? 'SGD' : 'USD',
                takeProfit: p.take_profit ?? undefined,
                stopLoss: p.stop_loss ?? undefined,
                feePaid: 0,
                openedAt: p.opened_at,
              })),
            })
          }
        } catch {
          // Offline fallback
        }
      },
    }),
    {
      name: 'stockpulse_paper_trading_v1',
    }
  )
)
