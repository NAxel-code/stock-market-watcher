/**
 * S2: session state from the API's market profiles. The browser keeps no trading hours or holidays of its own;
 * it only compares the clock with the session times the API sent.
 */
import type { MarketProfile, TradingDay } from '@/types/stock'

export interface SessionState {
  /** A session is running now. */
  open: boolean
  /** The exchange's local day being shown, when the API sent it. */
  day: TradingDay | null
  /** That day's sessions as minutes from local midnight, for drawing. */
  windows: Array<{ start: number; end: number }>
}

const toMinutes = (hhmm: string) => {
  const [h, m] = hhmm.split(':').map(Number)
  return h * 60 + m
}

/** The exchange's local calendar date (YYYY-MM-DD) at `now`. */
export function localDate(timeZone: string, now: Date): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(now)
}

export function sessionState(profile: MarketProfile, now: Date): SessionState {
  const days = [profile.today, ...profile.next_7_days]
  const open = days.some((d) =>
    d.sessions.some((s) => now >= new Date(s.start_sgt) && now < new Date(s.end_sgt))
  )
  const day = days.find((d) => d.date === localDate(profile.timezone, now)) ?? null
  const windows = (day?.sessions ?? []).map((s) => ({ start: toMinutes(s.start_local), end: toMinutes(s.end_local) }))
  return { open, day, windows }
}

const DAY_MS = 24 * 60 * 60 * 1000

/** Start of the Singapore calendar day containing `now` (SGT is UTC+8 all year, no daylight saving). */
export function sgtDayStart(now: Date): number {
  return Date.parse(`${localDate('Asia/Singapore', now)}T00:00:00+08:00`)
}

/** Where `now` falls on the SGT day, 0 at midnight to 1 at the next midnight. */
export function sgtDayPosition(now: Date): number {
  return (now.getTime() - sgtDayStart(now)) / DAY_MS
}

export interface RulerSegment {
  /** Fractions of the SGT day, 0 to 1. */
  start: number
  end: number
  /** The session is running now. */
  lit: boolean
}

/**
 * P6: the market's sessions on one SGT-day ruler, from the API's absolute SGT times. A US session that starts
 * late in the SGT evening is cut at midnight; the part after midnight comes from the previous day's session.
 */
export function sgtDaySegments(profile: MarketProfile, now: Date): RulerSegment[] {
  const day0 = sgtDayStart(now)
  const day1 = day0 + DAY_MS
  const days = [profile.previous_day, profile.today, ...profile.next_7_days].filter((d): d is TradingDay => Boolean(d))
  const seen = new Set<string>()
  const out: RulerSegment[] = []
  for (const s of days.flatMap((d) => d.sessions)) {
    const a = Date.parse(s.start_sgt)
    const b = Date.parse(s.end_sgt)
    if (b <= day0 || a >= day1 || seen.has(s.start_sgt)) continue
    seen.add(s.start_sgt)
    out.push({
      start: (Math.max(a, day0) - day0) / DAY_MS,
      end: (Math.min(b, day1) - day0) / DAY_MS,
      lit: now.getTime() >= a && now.getTime() < b,
    })
  }
  return out.sort((x, y) => x.start - y.start)
}

