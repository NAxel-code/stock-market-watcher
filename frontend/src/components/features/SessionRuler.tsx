'use client'

import { useNow } from '@/components/features/SessionBar'
import { useMarketProfiles } from '@/hooks/useMarketProfiles'
import { sgtDayPosition, sgtDaySegments } from '@/lib/sessions'
import { cn } from '@/lib/utils'
import type { Market } from '@/lib/markets'

const TICKS = [0, 6, 12, 18, 24]

/**
 * P6: every market's sessions on one SGT ruler, lit while they run, with one line for now across all rows.
 * No "Open"/"Closed" words: the light is the state (screen readers get it in the label). Sessions come from
 * the API's market profiles (S2); a market without a profile yet has an empty track.
 */
export function SessionRuler({ markets }: { markets: readonly Market[] }) {
  const now = useNow()
  const profiles = useMarketProfiles()
  const nowAt = now ? sgtDayPosition(now) : null

  const rows = markets.map((m) => {
    const profile = profiles?.find((p) => p.code === m)
    const segments = profile && now ? sgtDaySegments(profile, now) : []
    return { m, profile, segments, lit: segments.some((s) => s.lit) }
  })

  return (
    <div className="flex gap-3 rounded-lg border border-[#1f1f23] bg-[#0c0c0f] px-4 py-3" role="group" aria-label="Trading sessions, Singapore time">
      <div className="flex w-10 shrink-0 flex-col gap-2 font-mono text-xs font-semibold">
        {rows.map(({ m, lit }) => (
          <span key={m} className={cn('h-3 leading-3', lit ? 'text-[#f4f4f5]' : 'text-[#71717a]')}>{m}</span>
        ))}
        <span className="h-3 text-[10px] font-normal leading-3 text-[#52525b]">SGT</span>
      </div>

      <div className="relative flex-1">
        <div className="flex flex-col gap-2">
          {rows.map(({ m, profile, segments, lit }) => (
            <div key={m} className="flex h-3 items-center">
              <div
                className="relative h-2 w-full rounded-full bg-[#18181b]"
                role="img"
                aria-label={`${m}: ${lit ? 'in session now' : 'not in session now'}`}
                title={profile?.today.holiday ?? undefined}
                data-lit={lit}
              >
                {segments.map((s) => (
                  <span
                    key={s.start}
                    data-testid={`segment-${m}`}
                    className={cn('absolute inset-y-0 rounded-full', s.lit ? 'bg-[#00e599] shadow-[0_0_8px_#00e59980]' : 'bg-[#3f3f46]')}
                    style={{ left: `${s.start * 100}%`, width: `${(s.end - s.start) * 100}%` }}
                  />
                ))}
              </div>
            </div>
          ))}
          <div className="relative h-3 font-mono text-[10px] leading-3 text-[#52525b] tabular-nums">
            {TICKS.map((h) => (
              <span
                key={h}
                className={cn('absolute', h === 0 ? '' : h === 24 ? '-translate-x-full' : '-translate-x-1/2')}
                style={{ left: `${(h / 24) * 100}%` }}
              >
                {String(h).padStart(2, '0')}
              </span>
            ))}
          </div>
        </div>
        {nowAt !== null && (
          <span
            data-testid="ruler-now"
            className="pointer-events-none absolute -top-1 bottom-4 w-px bg-[#f4f4f5]"
            style={{ left: `${nowAt * 100}%` }}
            aria-hidden
          />
        )}
      </div>
    </div>
  )
}
