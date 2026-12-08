'use client'

import React, { useState, useMemo } from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { RefreshCw, AlertTriangle } from 'lucide-react'
import { useUIStore } from '@/stores/useUIStore'
import { fetchCalendarEvents } from '@/lib/api'
import { formatEventTitle } from '@/lib/formatters'
import { cn } from '@/lib/utils'
import { layerApiParam, type Layer } from '@/lib/markets'
import { layerEyebrow } from '@/components/layers/shared'
import type { CalendarEvent } from '@/types/stock'

export function CalendarPage({ layer }: { layer: Layer }) {
  const [typeFilter, setTypeFilter] = useState<'ALL' | CalendarEvent['type']>('ALL')
  const { language } = useUIStore()
  const isId = language === 'id'

  const { data, error, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['calendar-events', layer],
    queryFn: () => fetchCalendarEvents(layerApiParam(layer)),
    staleTime: 600_000,
  })

  const filteredEvents = useMemo(() => {
    const events = data?.events ?? []
    return events.filter((ev) => {
      return typeFilter === 'ALL' || ev.type === typeFilter
    })
  }, [data?.events, typeFilter])

  const qt = data?.quarter_tracker

  return (
    <div className="space-y-4 font-mono text-[#f4f4f5] pb-16">
      <div className="border-b border-[#222226] pb-3 flex items-end justify-between gap-3">
        <div>
          <div className="text-[10px] uppercase font-mono tracking-widest text-[#71717a]">
            {layerEyebrow(layer, language)} · {data?.as_of ? sgtStamp(data.as_of) : 'SGT'}
          </div>
          <h1 className="text-xl font-bold tracking-tight text-[#f4f4f5] mt-1">
            {isId ? 'Kalender Pasar Live' : 'Live Market Calendar'}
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

      {/* Live Quarter Tracker */}
      {qt && (
        <div className="bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-2.5">
          <div className="flex items-center justify-between pb-2 border-b border-[#222226]">
            <div>
              <div className="text-[10px] uppercase text-[#71717a]">{isId ? 'PELACAK KUARTAL LIVE' : 'LIVE QUARTER TRACKER'}</div>
              <h2 className="text-sm font-bold text-[#f4f4f5]">{qt.quarter_label}</h2>
            </div>
            <span className="text-[11px] font-bold text-[#a1a1aa]">
              DAY {qt.day_of_quarter} OF {qt.total_days} · {qt.days_left} DAYS LEFT ({qt.progress_pct}%)
            </span>
          </div>
          <div className="h-2 w-full bg-[#18181b] rounded-full overflow-hidden">
            <div className="h-full bg-[#f4f4f5]" style={{ width: `${qt.progress_pct}%` }} />
          </div>
        </div>
      )}

      {isError && (
        <div className="p-4 rounded border border-red-900/40 bg-[#0f0f12] text-xs text-red-400 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            {isId ? 'Belum terhubung' : 'Not connected'} · {error instanceof Error ? error.message : isId ? 'API tidak menjawab' : 'the API did not answer'}
          </span>
        </div>
      )}

      {/* Events Table */}
      <div className="bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-2 border-b border-[#222226]">
          <div>
            <div className="text-[10px] uppercase text-[#71717a]">{isId ? 'SUMBER DI SETIAP BARIS' : 'SOURCE ON EVERY ROW'}</div>
            <h2 className="text-sm font-bold text-[#f4f4f5]">
              {isId ? 'Laba, dividen, makro & libur bursa' : 'Earnings, dividends, macro & exchange holidays'}
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <div className="flex items-center gap-1">
              {(['ALL', 'EARNINGS', 'DIVIDEND', 'MACRO', 'HOLIDAY'] as const).map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setTypeFilter(cat)}
                  className={cn(
                    'px-2 py-0.5 rounded transition-colors text-xs font-semibold cursor-pointer',
                    typeFilter === cat
                      ? 'bg-[#f4f4f5] text-[#09090b] font-bold'
                      : 'bg-[#0f0f12] text-[#a1a1aa] border border-[#222226] hover:text-[#f4f4f5]'
                  )}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>
        </div>

        {isLoading ? (
          <div className="py-12 text-center text-xs text-[#71717a]">{isId ? 'Memuat…' : 'Loading…'}</div>
        ) : !data ? null : filteredEvents.length === 0 ? (
          <div className="py-8 text-center text-xs text-[#71717a]">
            {isId ? 'Tidak ada event jenis ini yang akan datang.' : 'No upcoming events of this type.'}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead>
                <tr className="border-b border-[#222226] text-[10px] uppercase text-[#71717a]">
                  <th className="py-2 font-normal">DATE</th>
                  <th className="py-2 font-normal">IN</th>
                  {layer === 'global' && <th className="py-2 font-normal">MKT</th>}
                  <th className="py-2 font-normal">TYPE</th>
                  <th className="py-2 font-normal">EVENT</th>
                  <th className="py-2 font-normal">SOURCE</th>
                  <th className="py-2 text-right font-normal">STATUS</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#222226]/70">
                {filteredEvents.map((ev, i) => (
                  <tr key={`${ev.ticker}-${ev.type}-${i}`} className="hover:bg-[#141418] transition-colors">
                    <td className="py-2.5 font-bold text-[#f4f4f5] whitespace-nowrap">{ev.date_label}</td>
                    <td className="py-2.5 text-[#a1a1aa] font-semibold whitespace-nowrap">
                      {ev.days_away === 0 ? 'TODAY' : ev.days_away > 0 ? `${ev.days_away}D` : `${Math.abs(ev.days_away)}D AGO`}
                    </td>
                    {layer === 'global' && (
                      <td className="py-2.5 whitespace-nowrap">
                        <span className="text-[10px] px-1.5 py-0.2 rounded bg-[#18181b] border border-[#27272a] text-[#a1a1aa] font-semibold">
                          {ev.market}
                        </span>
                      </td>
                    )}
                    <td className="py-2.5 text-[#a1a1aa] whitespace-nowrap">{ev.type}</td>
                    <td className="py-2.5 text-[#f4f4f5]">
                      {ev.ticker ? (
                        <Link href={`/stocks/${encodeURIComponent(ev.ticker)}`} className="hover:underline">
                          {formatEventTitle(ev)}
                        </Link>
                      ) : (
                        ev.event
                      )}
                    </td>
                    <td className="py-2.5 pr-3 text-[10px] text-[#71717a]">
                      {ev.source_url ? (
                        <a href={ev.source_url} target="_blank" rel="noopener noreferrer" className="hover:text-[#f4f4f5] hover:underline">
                          {ev.source}
                        </a>
                      ) : (
                        ev.source
                      )}
                    </td>
                    <td
                      className={cn(
                        'py-2.5 text-right text-[10px] font-bold whitespace-nowrap',
                        ev.status === 'CONFIRMED' ? 'text-emerald-400' : 'text-amber-400'
                      )}
                      title={ev.status === 'EST.' ? (isId ? 'Perkiraan, belum dikonfirmasi sumbernya' : 'Estimate, not confirmed by the source') : undefined}
                    >
                      {ev.status}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

/** The API sends ISO times (B3); shown here in Singapore time. */
function sgtStamp(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${d.toLocaleString('en-GB', {
    timeZone: 'Asia/Singapore',
    weekday: 'short',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).toUpperCase()} SGT`
}
