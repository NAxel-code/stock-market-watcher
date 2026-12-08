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
