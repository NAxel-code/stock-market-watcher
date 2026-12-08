'use client'

import { formatDay, formatPercent } from '@/lib/formatters'
import { cn } from '@/lib/utils'
import type { PerformancePoint, PortfolioSleeve } from '@/types/stock'

/**
 * P4: the Portfolio page's performance line and Group-model sleeves, drawn from /portfolio/analyze only.
 * Nothing here is typed in: no line without the API's points, no bar without the API's sleeves.
 */

function Panel({ kicker, title, children }: { kicker: string; title: string; children: React.ReactNode }) {
  return (
    <div className="p-3.5 rounded-md bg-[#0f0f12] border border-[#222226] flex flex-col gap-3 font-mono">
      <div>
        <div className="text-[10px] uppercase tracking-wider text-[#71717a]">{kicker}</div>
        <h3 className="text-sm font-bold text-[#f4f4f5] mt-0.5">{title}</h3>
      </div>
      {children}
    </div>
  )
}

const W = 300
const H = 80

function polyline(values: (number | null | undefined)[], lo: number, hi: number): string {
  const span = hi - lo || 1
  const step = values.length > 1 ? W / (values.length - 1) : 0
  return values
    .map((v, i) => (v === null || v === undefined ? null : `${(i * step).toFixed(1)},${(H - ((v - lo) / span) * H).toFixed(1)}`))
    .filter(Boolean)
    .join(' ')
}

export function PerformancePanel({ points, benchmark, isId }: { points: PerformancePoint[]; benchmark?: string | null; isId: boolean }) {
  const benchName = benchmark ? benchmark.replace(/\.L$/, '') : null
  const values = points.flatMap((p) => [p.portfolio, ...(p.benchmark != null ? [p.benchmark] : [])])
  const lo = Math.min(...values)
  const hi = Math.max(...values)
  const last = points[points.length - 1]
  return (
    <Panel kicker={isId ? 'KINERJA / INDEKS 100' : 'PERFORMANCE / INDEXED TO 100'} title={isId ? 'Kepemilikan hari ini vs acuan, 1 tahun' : "Today's holdings vs benchmark, 1 year"}>
      {points.length < 2 ? (
        <p className="text-xs text-[#a1a1aa]">
          <span className="text-[#f4f4f5] font-semibold">{isId ? 'Belum terhubung' : 'Not connected'}</span>
          {isId ? ' · tidak semua kepemilikan punya riwayat harga setahun' : ' · not every holding has a year of price history'}
        </p>
      ) : (
        <>
          <div className="flex items-center gap-3 text-[10px]">
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-[#f4f4f5]" />
              <span className="text-[#f4f4f5] font-bold">{isId ? 'PORTOFOLIO' : 'PORTFOLIO'} {formatPercent(last.portfolio - 100)}</span>
            </span>
            {benchName && last.benchmark != null && (
              <span className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#71717a]" />
                <span className="text-[#a1a1aa]">{benchName} {formatPercent(last.benchmark - 100)}</span>
              </span>
            )}
          </div>
          <svg className="w-full h-28 overflow-visible" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
               aria-label={isId ? 'Grafik kinerja portofolio terhadap acuan' : 'Portfolio performance against the benchmark'}>
            <polyline fill="none" stroke="#71717a" strokeWidth="1.5" strokeDasharray="3 3" vectorEffect="non-scaling-stroke"
                      points={polyline(points.map((p) => p.benchmark), lo, hi)} />
            <polyline fill="none" stroke="#f4f4f5" strokeWidth="2" vectorEffect="non-scaling-stroke"
                      points={polyline(points.map((p) => p.portfolio), lo, hi)} />
          </svg>
          <div className="flex justify-between text-[10px] text-[#71717a] border-t border-[#222226] pt-1">
            <span>{formatDay(points[0].date)}</span>
            <span>{formatDay(last.date)}</span>
          </div>
          <p className="text-[10px] text-[#71717a]">
            {isId
              ? 'Bobot hari ini, tiap saham dalam mata uang listingnya (tanpa efek kurs).'
              : "Today's weights, each holding in its listing currency (FX moves not included)."}
          </p>
        </>
      )}
    </Panel>
  )
}

export function SleevesPanel({ sleeves, isId }: { sleeves: PortfolioSleeve[]; isId: boolean }) {
  return (
    <Panel kicker={isId ? 'MODEL GROUP / TARGET LIMA SLEEVE' : 'GROUP MODEL / FIVE-SLEEVE TARGETS'} title={isId ? 'Sleeve vs target' : 'Sleeves vs target'}>
      {sleeves.length === 0 ? (
        <p className="text-xs text-[#a1a1aa]">
          <span className="text-[#f4f4f5] font-semibold">{isId ? 'Belum terhubung' : 'Not connected'}</span>
          {isId ? ' · API tidak mengirim sleeve' : ' · the API sent no sleeves'}
        </p>
      ) : (
        <div className="space-y-2.5 text-xs">
          {sleeves.map((s) => {
            const gap = Math.round(s.gap_points)
            const over = gap > 0
            return (
              <div key={s.key}>
                <div className="flex items-center justify-between gap-2 text-[11px] mb-1">
                  <span className="text-[#f4f4f5] font-medium">{s.name}</span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <span className="font-bold text-[#f4f4f5]">{Math.round(s.weight_percent)}% / {Math.round(s.target_percent)}%</span>
                    {gap !== 0 && (
                      <span className={cn(
                        'text-[9px] font-bold px-1.5 rounded border',
                        s.rebalance
                          ? over ? 'bg-amber-500/10 text-amber-400 border-amber-500/30' : 'bg-[#141418] text-red-400 border-[#222226]'
                          : 'bg-[#141418] text-[#71717a] border-[#222226]'
                      )}>
                        {over ? '+' : '−'}{Math.abs(gap)} {isId ? 'POIN' : 'PTS'} {over ? (isId ? 'LEBIH' : 'OVER') : (isId ? 'KURANG' : 'UNDER')}
                        {s.rebalance ? ` · ${isId ? 'REBALANS' : 'REBALANCE'}` : ''}
                      </span>
                    )}
                  </div>
                </div>
                <div className="h-1.5 w-full bg-[#1c1c21] rounded-full overflow-hidden">
                  <div
                    className={cn('h-full rounded-full', s.rebalance && over ? 'bg-amber-400' : 'bg-[#a1a1aa]')}
                    style={{ width: `${Math.min(100, s.target_percent > 0 ? (s.weight_percent / s.target_percent) * 100 : 0)}%` }}
                  />
                </div>
                <div className="text-[10px] text-[#71717a] mt-0.5 truncate">
                  {s.tickers.length > 0 ? s.tickers.join(', ') : isId ? 'Belum ada kepemilikan' : 'No holdings yet'}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </Panel>
  )
}
