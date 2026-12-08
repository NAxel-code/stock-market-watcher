'use client'

import { useCallback, useSyncExternalStore } from 'react'
import { useMarketProfile } from '@/hooks/useMarketProfiles'
import { MARKET_META, getMarketLocalTime, type Market } from '@/lib/markets'
import { sessionState } from '@/lib/sessions'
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

/** Compact "● Open · 10:42 WIB" status; sessions and holidays from the API (S2). */
export function SessionDot({ market, showName = false }: { market: Market; showName?: boolean }) {
  const now = useNow()
  const profile = useMarketProfile(market)
  const language = useUIStore((s) => s.language)
  if (!now) return <span className="inline-block h-4 w-16" />
  const state = profile ? sessionState(profile, now) : null
  const { minutes } = getMarketLocalTime(market, now)
  const isId = language === 'id'
  const label = state === null ? '—' : state.open ? (isId ? 'Buka' : 'Open') : isId ? 'Tutup' : 'Closed'
  return (
    <span
      className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs text-[#a1a1aa]"
      title={state?.day?.holiday ?? undefined}
    >
      <span
        className={cn('h-1.5 w-1.5 rounded-full', state === null ? 'bg-[#3f3f46]' : state.open ? 'bg-[#00e599]' : 'bg-[#ff3b56]')}
        aria-hidden
      />
      {showName && <span className="font-medium text-[#e4e4e7]">{market}</span>}
      <span>{label}</span>
      <span className="font-mono tabular-nums text-[#71717a]">
        {fmt(minutes)} {MARKET_META[market].tzLabel}
      </span>
    </span>
  )
}

/** 24h timeline of the market's local day: trading windows, and a marker for now. */
export function SessionBar({ market, className }: { market: Market; className?: string }) {
  const now = useNow()
  const profile = useMarketProfile(market)
  const local = now ? getMarketLocalTime(market, now) : null
  const state = now && profile ? sessionState(profile, now) : null
  const windows = state?.windows ?? []
  const open = state?.open ?? false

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
