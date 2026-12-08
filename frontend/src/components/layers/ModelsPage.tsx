'use client'

import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { RefreshCw, AlertTriangle } from 'lucide-react'
import { selectIsAdmin, useUIStore } from '@/stores/useUIStore'
import { fetchModelsOverview } from '@/lib/api'
import { formatCurrency } from '@/lib/formatters'
import { cn } from '@/lib/utils'
import { layerApiParam, type Layer } from '@/lib/markets'
import { LayerHeader, Panel, layerEyebrow } from '@/components/layers/shared'

/** A1: trend signals and portfolio totals are Group-only (admin role until Group membership exists). */
export function ModelsPage({ layer }: { layer: Layer }) {
  const isAdmin = useUIStore(selectIsAdmin)
  const language = useUIStore((s) => s.language)
  if (!isAdmin) {
    const isId = language === 'id'
    return (
      <div className="space-y-5 pb-16">
        <LayerHeader layer={layer} title={isId ? 'Model dan risiko' : 'Models and risk'} />
        <Panel>
          <p className="py-8 text-center text-sm text-[#71717a]">
            {isId
              ? 'Sinyal tren dan stress test hanya untuk Group. Masuk dengan akun Group untuk melihatnya.'
              : 'Trend signals and stress tests are restricted to the Group. Sign in with a Group account to see them.'}
          </p>
        </Panel>
      </div>
    )
  }
  return <ModelsContent layer={layer} />
}

function ModelsContent({ layer }: { layer: Layer }) {
  const { displayCurrency, language } = useUIStore()
  const baseCurrency = displayCurrency === 'NATIVE' ? 'USD' : displayCurrency

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['models-overview', layer, baseCurrency],
    queryFn: () => fetchModelsOverview(baseCurrency, layerApiParam(layer)),
    staleTime: 300_000,
  })

  return (
    <div className="space-y-4 font-mono text-[#f4f4f5] pb-16">
      <div className="border-b border-[#222226] pb-3 flex items-end justify-between gap-3">
        <div>
          <div className="text-[10px] uppercase font-mono tracking-widest text-[#71717a]">
            {layerEyebrow(layer, language)} · {baseCurrency}
          </div>
          <h1 className="text-xl font-bold tracking-tight text-[#f4f4f5] mt-1">
            Models and risk
          </h1>
        </div>
        <button
          type="button"
          onClick={() => refetch()}
          disabled={isFetching}
          className="px-2.5 py-1 rounded border border-[#222226] bg-[#0f0f12] text-xs text-[#a1a1aa] hover:text-[#f4f4f5] flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
        >
          <RefreshCw className={cn('h-3.5 w-3.5', isFetching && 'animate-spin')} />
          <span>Refresh</span>
        </button>
      </div>

      {isError && (
        <div className="p-4 rounded border border-red-900/40 bg-[#0f0f12] text-xs text-red-400 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>Failed to compute live trend signals and stress tests.</span>
        </div>
      )}

      {/* 2-Column: Live 10M Trend Signals & Live Exposure Concentration */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-3">
          <div className="pb-2 border-b border-[#222226]">
            <div className="text-[10px] uppercase text-[#71717a]">TREND SLEEVE RULE / LIVE CLOSE VS 10-MONTH SMA</div>
            <h2 className="text-sm font-bold text-[#f4f4f5]">Trend signals</h2>
          </div>

          {isLoading ? (
            <div className="py-10 text-center text-xs text-[#71717a]">Computing 10-month SMAs...</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-mono">
                <thead>
                  <tr className="border-b border-[#222226] text-[10px] uppercase text-[#71717a]">
                    <th className="py-2 font-normal">ASSET</th>
                    <th className="py-2 text-right font-normal">MONTH-END</th>
                    <th className="py-2 text-right font-normal">10M SMA</th>
                    <th className="py-2 text-right font-normal">DIST</th>
                    <th className="py-2 text-right font-normal">SIGNAL</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#222226]/70">
                  {(data?.trend_signals ?? []).map((row) => (
                    <tr key={row.ticker} className="hover:bg-[#141418]">
                      <td className="py-2 font-medium text-[#f4f4f5]">{row.asset}</td>
                      <td className="py-2 text-right tabular-nums">{row.month_end !== null ? row.month_end.toFixed(2) : '—'}</td>
                      <td className="py-2 text-right text-[#a1a1aa] tabular-nums">{row.sma_10m !== null ? row.sma_10m.toFixed(2) : '—'}</td>
                      <td className={cn('py-2 text-right tabular-nums', (row.distance_pct ?? 0) >= 0 ? 'text-emerald-400' : 'text-red-400')}>
                        {row.distance_pct !== null ? `${row.distance_pct >= 0 ? '+' : ''}${row.distance_pct}%` : '—'}
                      </td>
                      <td className="py-2 text-right font-bold">
                        <span className={cn(
                          'px-1.5 py-0.5 rounded text-[10px]',
                          row.signal === 'HOLD' ? 'bg-emerald-500/15 text-emerald-400' : row.signal === 'CASH' ? 'bg-amber-500/15 text-amber-400' : 'bg-[#18181b] text-[#71717a]'
                        )}>
                          {row.signal}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="pt-2 border-t border-[#222226] text-[10px] text-[#71717a] font-sans">
            Above 10-month SMA = HOLD. Below 10-month SMA at month-end = CASH. Computed from live Yahoo Finance monthly closes.
          </div>
        </div>

        {/* Live Exposure Concentration */}
        <div className="bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-3">
          <div className="pb-2 border-b border-[#222226]">
            <div className="text-[10px] uppercase text-[#71717a]">LIVE SAMPLE PORTFOLIO EXPOSURE</div>
            <h2 className="text-sm font-bold text-[#f4f4f5]">Concentration</h2>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="p-3 rounded bg-[#141418] border border-[#222226]">
              <div className="text-[10px] text-[#71717a] uppercase font-bold">TOP 3 WEIGHT</div>
              <div className="text-2xl font-bold text-emerald-400 mt-1 tabular-nums">
                {data?.concentration ? `${data.concentration.top3_pct.toFixed(1)}%` : '—'}
              </div>
              <div className="text-[10px] text-[#a1a1aa] mt-1 truncate">
                {data ? (data.concentration?.top3_tickers.join(' · ') ?? data.portfolio_status?.reason ?? 'Not connected') : 'Loading...'}
              </div>
            </div>

            <div className="p-3 rounded bg-[#141418] border border-[#222226]">
              <div className="text-[10px] text-[#71717a] uppercase font-bold">LARGEST POSITION</div>
              <div className="text-2xl font-bold text-amber-400 mt-1 tabular-nums">
                {data?.concentration ? `${data.concentration.largest_pct.toFixed(1)}%` : '—'}
              </div>
              <div className="text-[10px] text-[#a1a1aa] mt-1">
                {data?.concentration?.largest_ticker || '—'} · 12% TRIM RULE
              </div>
            </div>

            <div className="p-3 rounded bg-[#141418] border border-[#222226] col-span-2">
              <div className="text-[10px] text-[#71717a] uppercase font-bold">LIVE CURRENCY EXPOSURE</div>
              <div className="text-xs font-bold text-[#f4f4f5] mt-2 flex flex-wrap gap-3">
                {data
                  ? data.concentration
                    ? Object.entries(data.concentration.by_currency).map(([curr, pct]) => (
                        <span key={curr}>{curr} {pct.toFixed(1)}%</span>
                      ))
                    : 'Not connected'
                  : 'Loading...'}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Live First-Order Stress Tests */}
      <div className="bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-3">
        <div className="pb-2 border-b border-[#222226]">
          <div className="text-[10px] uppercase text-[#71717a]">FIRST-ORDER: LIVE WEIGHT × SHOCK</div>
          <h2 className="text-sm font-bold text-[#f4f4f5]">
            Stress tests {data?.total_value_base != null ? `ON ${formatCurrency(data.total_value_base, baseCurrency)} PORTFOLIO` : ''}
          </h2>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono">
            <thead>
              <tr className="border-b border-[#222226] text-[10px] uppercase text-[#71717a]">
                <th className="py-2 font-normal">SCENARIO</th>
                <th className="py-2 font-normal">EXPOSURE HIT</th>
                <th className="py-2 text-right font-normal">PORTFOLIO %</th>
                <th className="py-2 text-right font-normal">IMPACT ({baseCurrency})</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#222226]/70">
              {(data?.stress_tests ?? []).map((st) => (
                <tr key={st.scenario} className="hover:bg-[#141418]">
                  <td className="py-2.5 font-bold text-[#f4f4f5]">{st.scenario}</td>
                  <td className="py-2.5 text-[#a1a1aa]">{st.hits}</td>
                  <td className="py-2.5 text-right font-bold text-red-400 tabular-nums">{st.portfolio_pct.toFixed(2)}%</td>
                  <td className="py-2.5 text-right font-bold text-red-400 tabular-nums">
                    {formatCurrency(st.impact_base, baseCurrency)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
