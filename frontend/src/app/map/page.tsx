'use client'

import React, { useState, useMemo } from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { useUIStore } from '@/stores/useUIStore'
import { fetchBatchQuotes } from '@/lib/api'
import { formatCurrency, formatMarketCap } from '@/lib/formatters'
import { cn } from '@/lib/utils'

const MARKET_UNIVERSES: Record<'US' | 'ID' | 'SG', string[]> = {
  US: ['NVDA', 'AAPL', 'MSFT', 'AMZN', 'GOOGL', 'META', 'TSLA', 'AMD', 'JPM', 'V', 'LLY', 'JNJ', 'WMT', 'XOM', 'NFLX', 'DIS'],
  ID: ['BBCA.JK', 'BBRI.JK', 'BMRI.JK', 'BBNI.JK', 'TLKM.JK', 'ASII.JK', 'ADRO.JK', 'ICBP.JK'],
  SG: ['D05.SI', 'O39.SI', 'U11.SI', 'Z74.SI', 'C6L.SI', 'BN4.SI'],
}

export default function MarketMapPage() {
  const [market, setMarket] = useState<'US' | 'ID' | 'SG'>('US')
  const [mode, setMode] = useState<'1D' | 'FROM HIGH'>('1D')
  const [selectedTicker, setSelectedTicker] = useState<string>('NVDA')
  const { language } = useUIStore()
  const isId = language === 'id'

  const tickers = MARKET_UNIVERSES[market]
  const { data: quotes, isLoading } = useQuery({
    queryKey: ['market-map', market],
    queryFn: () => fetchBatchQuotes(tickers),
    staleTime: 60_000,
  })

  const tiles = useMemo(() => {
    const list = quotes ?? []
    const totalCap = list.reduce((sum, q) => sum + (q.market_cap || 0), 0)
    return list.map((q) => ({
      ticker: q.ticker,
      name: q.company_name,
      sector: q.sector || 'Equities',
      currency: q.currency || (market === 'ID' ? 'IDR' : market === 'SG' ? 'SGD' : 'USD'),
      price: q.current_price,
      change1D: q.change_percent,
      fromHigh: q.distance_from_52w_high ?? 0,
      marketCap: q.market_cap,
      sharePct: totalCap > 0 && q.market_cap ? ((q.market_cap / totalCap) * 100).toFixed(1) : '—',
    }))
  }, [quotes, market])

  const selected = tiles.find((t) => t.ticker === selectedTicker) || tiles[0]

  return (
    <div className="space-y-4 font-mono text-[#f4f4f5] pb-16">
      <div className="border-b border-[#222226] pb-3">
        <div className="text-[10px] uppercase font-mono tracking-widest text-[#71717a]">
          {isId ? `PETA PASAR LIVE / ${market} · ${tickers.length} EMITEN` : `LIVE MARKET MAP / ${market} · ${tickers.length} NAMES`}
        </div>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mt-1">
          <h1 className="text-xl font-bold tracking-tight text-[#f4f4f5]">
            {isId ? 'Peta pasar' : 'Market map'}
          </h1>

          <div className="flex items-center gap-3 text-xs">
            <div className="flex items-center gap-1 bg-[#0f0f12] p-1 rounded border border-[#222226]">
              {(['US', 'ID', 'SG'] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => {
                    setMarket(m)
                    setSelectedTicker(MARKET_UNIVERSES[m][0])
                  }}
                  className={cn(
                    'px-2 py-0.5 rounded font-bold transition-colors cursor-pointer',
                    market === m ? 'bg-[#f4f4f5] text-[#09090b]' : 'text-[#71717a] hover:text-[#f4f4f5]'
                  )}
                >
                  {m}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-1 bg-[#0f0f12] p-1 rounded border border-[#222226]">
              {(['1D', 'FROM HIGH'] as const).map((md) => (
                <button
                  key={md}
                  type="button"
                  onClick={() => setMode(md)}
                  className={cn(
                    'px-2 py-0.5 rounded font-bold transition-colors cursor-pointer',
                    mode === md ? 'bg-[#f4f4f5] text-[#09090b]' : 'text-[#71717a] hover:text-[#f4f4f5]'
                  )}
                >
                  {md}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-3">
          {isLoading ? (
            <div className="h-80 flex items-center justify-center text-xs text-[#71717a]">
              Loading live {market} market quotes...
            </div>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 min-h-[20rem]">
              {tiles.map((tile) => {
                const metric = mode === '1D' ? tile.change1D : tile.fromHigh
                const isPos = metric >= 0
                const isSelected = selected?.ticker === tile.ticker
                return (
                  <button
                    key={tile.ticker}
                    type="button"
                    onClick={() => setSelectedTicker(tile.ticker)}
                    className={cn(
                      'p-2.5 rounded border text-left transition-all cursor-pointer flex flex-col justify-between',
                      isSelected ? 'ring-2 ring-[#f4f4f5]' : 'hover:border-[#3f3f46]',
                      metric >= 3
                        ? 'bg-emerald-950/35 border-emerald-800/50'
                        : metric >= 0
                        ? 'bg-[#141418] border-[#222226]'
                        : metric <= -10
                        ? 'bg-red-950/40 border-red-900/50'
                        : 'bg-red-950/20 border-red-900/35'
                    )}
                  >
                    <div>
                      <div className="font-bold text-[#f4f4f5] text-sm">{tile.ticker}</div>
                      <div className="text-[9px] text-[#71717a] truncate">{tile.sector}</div>
                    </div>
                    <div className="mt-2">
                      <div className="text-xs font-medium text-[#f4f4f5] tabular-nums">
                        {formatCurrency(tile.price, tile.currency)}
                      </div>
                      <div className={cn('text-xs font-bold tabular-nums', isPos ? 'text-emerald-400' : 'text-red-400')}>
                        {isPos ? '+' : ''}{metric.toFixed(2)}%
                      </div>
                    </div>
                  </button>
                )
              })}
            </div>
          )}
        </div>

        {/* Drilldown Panel */}
        <div className="bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-3">
          <div className="pb-2 border-b border-[#222226]">
            <div className="text-[10px] uppercase text-[#71717a]">SELECTED TILE</div>
            <h2 className="text-sm font-bold text-[#f4f4f5]">
              {selected ? `${selected.ticker} · ${selected.name}` : 'Select a tile'}
            </h2>
          </div>

          {selected && (
            <div className="space-y-2 text-xs">
              <div className="flex justify-between py-1 border-b border-[#222226]/70">
                <span className="text-[#71717a]">Price</span>
                <span className="font-bold text-[#f4f4f5] tabular-nums">{formatCurrency(selected.price, selected.currency)}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-[#222226]/70">
                <span className="text-[#71717a]">1D Change</span>
                <span className={cn('font-bold tabular-nums', selected.change1D >= 0 ? 'text-emerald-400' : 'text-red-400')}>
                  {selected.change1D >= 0 ? '+' : ''}{selected.change1D.toFixed(2)}%
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-[#222226]/70">
                <span className="text-[#71717a]">From 52W High</span>
                <span className={cn('font-bold tabular-nums', selected.fromHigh >= 0 ? 'text-emerald-400' : 'text-red-400')}>
                  {selected.fromHigh.toFixed(2)}%
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-[#222226]/70">
                <span className="text-[#71717a]">Market Cap</span>
                <span className="text-[#f4f4f5] tabular-nums">{formatMarketCap(selected.marketCap, selected.currency)}</span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-[#71717a]">Share of {market} Map</span>
                <span className="text-[#f4f4f5] tabular-nums">{selected.sharePct}%</span>
              </div>

              <Link
                href={`/stocks/${encodeURIComponent(selected.ticker)}`}
                className="block w-full text-center mt-3 py-2 rounded bg-[#f4f4f5] text-[#09090b] font-bold text-xs hover:bg-white transition-colors"
              >
                Open Technical Desk →
              </Link>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
