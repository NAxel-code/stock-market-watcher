'use client'

import { useCallback, useSyncExternalStore } from 'react'
import {
  MARKET_META,
  getMarketLocalTime,
  getSessionWindows,
  isWithinSession,
  type Market,
} from '@/lib/markets'
import { useUIStore } from '@/stores/useUIStore'
import { cn } from '@/lib/utils'

/** Current time, rounded down to `intervalMs`; null during server render (avoids hydration mismatch). */
export function useNow(intervalMs = 30_000): Date | null {
  const subscribe = useCallback(
    (onTick: () => void) => {
      const id = window.setInterval(onTick, intervalMs)
      return () => window.clearInterval(id)
    },
    [intervalMs]
  )
  const ts = useSyncExternalStore(
    subscribe,
    () => Math.floor(Date.now() / intervalMs) * intervalMs,
    () => null
  )
  return ts === null ? null : new Date(ts)
}

const DAY = 24 * 60
const fmt = (m: number) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`

/** Compact "● Open · 10:42 WIB" status. */
export function SessionDot({ market, showName = false }: { market: Market; showName?: boolean }) {
  const now = useNow()
  const language = useUIStore((s) => s.language)
  if (!now) return <span className="inline-block h-4 w-16" />
  const open = isWithinSession(market, now)
  const { minutes } = getMarketLocalTime(market, now)
  const isId = language === 'id'
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs text-[#a1a1aa]">
      <span className={cn('h-1.5 w-1.5 rounded-full', open ? 'bg-[#00e599]' : 'bg-[#ff3b56]')} aria-hidden />
      {showName && <span className="font-medium text-[#e4e4e7]">{market}</span>}
      <span>{open ? (isId ? 'Buka' : 'Open') : isId ? 'Tutup' : 'Closed'}</span>
      <span className="font-mono tabular-nums text-[#71717a]">
        {fmt(minutes)} {MARKET_META[market].tzLabel}
      </span>
    </span>
  )
}

/** 24h timeline of the market's local day: trading windows, and a marker for now. */
export function SessionBar({ market, className }: { market: Market; className?: string }) {
  const now = useNow()
  const local = now ? getMarketLocalTime(market, now) : null
  const windows = local ? getSessionWindows(market, local.weekday) : []
  const open = now ? isWithinSession(market, now) : false

  return (
    <div className={cn('flex items-center gap-3', className)}>
      <span
        className={cn('h-2.5 w-2.5 shrink-0 rounded-full', open ? 'bg-[#00e599]' : 'bg-[#ff3b56]')}
        aria-hidden
      />
      <div
        className="relative h-1.5 flex-1 rounded-full bg-[#18181b]"
        role="img"
        aria-label={`${MARKET_META[market].name.en}: ${open ? 'open' : 'closed'}`}
      >
        {windows.map((w) => (
          <span
            key={w.start}
            className={cn('absolute inset-y-0 rounded-full', open ? 'bg-[#00e599]/80' : 'bg-[#ff3b56]/40')}
            style={{ left: `${(w.start / DAY) * 100}%`, width: `${((w.end - w.start) / DAY) * 100}%` }}
          />
        ))}
        {local && (
          <span
            className="absolute -top-1 h-3.5 w-0.5 rounded bg-[#f4f4f5]"
            style={{ left: `${(local.minutes / DAY) * 100}%` }}
          />
        )}
      </div>
    </div>
  )
}
