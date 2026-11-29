'use client'

import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { RefreshCw, AlertTriangle } from 'lucide-react'
import { useUIStore } from '@/stores/useUIStore'
import { fetchMacroIntelligence } from '@/lib/api'
import { cn } from '@/lib/utils'

export default function MacroPage() {
  const { language } = useUIStore()
  const isId = language === 'id'

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['macro-intelligence'],
    queryFn: fetchMacroIntelligence,
    staleTime: 300_000,
  })

  return (
    <div className="space-y-4 font-mono text-[#f4f4f5] pb-16">
      <div className="border-b border-[#222226] pb-3 flex items-end justify-between gap-3">
        <div>
          <div className="text-[10px] uppercase font-mono tracking-widest text-[#71717a]">
            MACRO / LIVE US TREASURY · MAS SORA · WORLD BANK CPI · FX
          </div>
          <h1 className="text-xl font-bold tracking-tight text-[#f4f4f5] mt-1">
            {isId ? 'Suku bunga dan makro' : 'Rates and macro'}
          </h1>
        </div>
        <button
          type="button"
          onClick={() => refetch()}
          disabled={isFetching}
          className="px-2.5 py-1 rounded border border-[#222226] bg-[#0f0f12] text-xs text-[#a1a1aa] hover:text-[#f4f4f5] flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
        >
          <RefreshCw className={cn('h-3.5 w-3.5', isFetching && 'animate-spin')} />
          <span>{isId ? 'Muat Ulang' : 'Refresh'}</span>
        </button>
      </div>

      {isError && (
        <div className="p-4 rounded border border-red-900/40 bg-[#0f0f12] text-xs text-red-400 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>Failed to load live macro feeds.</span>
        </div>
      )}

      {/* Live FX Strip */}
      {data?.fx && data.fx.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {data.fx.map((item) => {
            const pos = item.change_percent >= 0
            return (
              <div key={item.ticker} className="p-3 rounded-md bg-[#0f0f12] border border-[#222226]">
                <div className="text-[10px] text-[#71717a] uppercase">{item.ticker.replace('=X', '')}</div>
                <div className="text-lg font-bold text-[#f4f4f5] mt-0.5 tabular-nums">
                  {item.price.toLocaleString('en-US', { maximumFractionDigits: item.price > 100 ? 2 : 4 })}
                </div>
                <div className={cn('text-[11px] font-semibold tabular-nums', pos ? 'text-emerald-400' : 'text-red-400')}>
                  {pos ? '+' : ''}{item.change_percent.toFixed(2)}%
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* Yield Curve & Inflation */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Left: Live US Treasury Yield Curve */}
        <div className="bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-[#222226]">
            <div>
              <div className="text-[10px] uppercase text-[#71717a]">
                {data?.treasury.source || 'US TREASURY / PAR YIELDS'}
              </div>
              <h2 className="text-sm font-bold text-[#f4f4f5]">
                {isId ? 'Kurva imbal hasil AS (Live vs 1B lalu)' : 'US Yield Curve (Live vs 1M ago)'}
              </h2>
            </div>
            {data?.treasury.as_of_date && (
              <span className="text-[10px] text-[#a1a1aa]">AS OF {data.treasury.as_of_date}</span>
            )}
          </div>

          {isLoading ? (
            <div className="py-12 text-center text-xs text-[#71717a]">Loading live US Treasury curve...</div>
          ) : (
            <>
              <div className="grid grid-cols-4 sm:grid-cols-8 gap-2">
                {(data?.treasury.curve ?? []).map((pt) => (
                  <div key={pt.tenor} className="p-2 rounded bg-[#141418] border border-[#222226] text-center">
                    <div className="text-[10px] text-[#71717a]">{pt.tenor}</div>
                    <div className="text-xs font-bold text-[#f4f4f5] mt-1 tabular-nums">
                      {pt.yield_pct !== null ? `${pt.yield_pct.toFixed(2)}%` : '—'}
                    </div>
                    {pt.change_1m_bps !== null && (
                      <div className={cn('text-[9px] tabular-nums mt-0.5', pt.change_1m_bps >= 0 ? 'text-amber-400' : 'text-emerald-400')}>
                        {pt.change_1m_bps >= 0 ? '+' : ''}{pt.change_1m_bps} bps
                      </div>
                    )}
                  </div>
                ))}
              </div>

              <div className="space-y-1.5 text-xs pt-2 border-t border-[#222226]">
                <div className="flex justify-between py-1 border-b border-[#222226]/70">
                  <span className="text-[#a1a1aa]">US 10Y − 2Y Spread</span>
                  <span className={cn('font-bold tabular-nums', (data?.treasury.spread_10y_2y ?? 0) >= 0 ? 'text-emerald-400' : 'text-red-400')}>
                    {data?.treasury.spread_10y_2y !== null && data?.treasury.spread_10y_2y !== undefined
                      ? `${data.treasury.spread_10y_2y >= 0 ? '+' : ''}${data.treasury.spread_10y_2y.toFixed(2)}%`
                      : 'N/A'}
                  </span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-[#a1a1aa]">Singapore SORA (Overnight · {data?.mas.source})</span>
                  <span className="font-bold text-[#f4f4f5] tabular-nums">
                    {data?.mas.sora_pct !== null && data?.mas.sora_pct !== undefined
                      ? `${data.mas.sora_pct.toFixed(3)}% (${data.mas.as_of})`
                      : 'Unavailable'}
                  </span>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Right: Live World Bank CPI Inflation */}
        <div className="bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-3">
          <div className="pb-2 border-b border-[#222226]">
            <div className="text-[10px] uppercase text-[#71717a]">WORLD BANK OPEN DATA · ANNUAL CPI</div>
            <h2 className="text-sm font-bold text-[#f4f4f5]">{isId ? 'Inflasi (CPI)' : 'Inflation (CPI)'}</h2>
          </div>

          {isLoading ? (
            <div className="py-12 text-center text-xs text-[#71717a]">Loading World Bank CPI data...</div>
          ) : (
            <div className="grid grid-cols-2 gap-3">
              {(data?.inflation ?? []).map((item) => (
                <div key={item.country} className="p-3 rounded bg-[#141418] border border-[#222226]">
                  <div className="text-[10px] text-[#71717a] uppercase font-bold">{item.label}</div>
                  <div className="text-2xl font-bold text-[#f4f4f5] mt-1 tabular-nums">{item.cpi_pct.toFixed(2)}%</div>
                  <div className="text-[10px] text-[#a1a1aa] mt-1">
                    {item.period} · {item.source}
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="pt-2 border-t border-[#222226] text-[10px] text-[#71717a] font-sans">
            Sources: US Department of the Treasury daily par yield curve CSV, Monetary Authority of Singapore (MAS) Open API, World Bank Indicators API, and Yahoo Finance FX telemetry.
          </div>
        </div>
      </div>
    </div>
  )
}
