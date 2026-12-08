import { describe, it, expect, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { CalendarEvent, CalendarEventsResponse } from '@/types/stock'

const fetchCalendarEvents = vi.fn()
vi.mock('@/lib/api', () => ({ fetchCalendarEvents: (...a: unknown[]) => fetchCalendarEvents(...a) }))

import { useUIStore } from '@/stores/useUIStore'
import { CalendarPage } from './CalendarPage'

const ev = (over: Partial<CalendarEvent>): CalendarEvent => ({
  date_iso: '2026-12-25', date_label: 'FRI 25 DEC', days_away: 17, market: 'SGX', type: 'HOLIDAY', ticker: null,
  event: 'SGX closed: Exchange holiday', status: 'CONFIRMED', source: 'exchange_calendars 4.13.4', source_url: null, ...over,
})

const feed: CalendarEventsResponse = {
  as_of: '2026-12-08T17:00:00+08:00',
  market: 'GLOBAL',
  quarter_tracker: { quarter_label: 'Q4 2026', day_of_quarter: 69, total_days: 92, days_left: 23, progress_pct: 75 },
  events: [
    ev({ type: 'EARNINGS', ticker: 'D05.SI', event: 'D05.SI Earnings Release', status: 'EST.', source: 'Yahoo Finance', date_iso: '2027-02-09', days_away: 63 }),
    ev({ type: 'MACRO', market: 'US', event: 'FOMC rate decision', source: 'Federal Reserve', source_url: 'https://www.federalreserve.gov/x' }),
    ev({}),
  ],
}

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <CalendarPage layer="global" />
    </QueryClientProvider>
  )
}

describe('CalendarPage (Stage 4, page 5)', () => {
  beforeEach(() => {
    fetchCalendarEvents.mockReset()
    useUIStore.setState({ language: 'en' })
  })

  it('names the source on every row instead of one typed-in source for the table', async () => {
    fetchCalendarEvents.mockResolvedValue(feed)
    renderPage()
    expect(await screen.findByText('Yahoo Finance')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Federal Reserve' })).toHaveAttribute('href', 'https://www.federalreserve.gov/x')
    expect(screen.getByText('exchange_calendars 4.13.4')).toBeInTheDocument()
    expect(screen.queryByText(/YFINANCE/i)).toBeNull()
  })

  it('lists exchange holidays and filters to them', async () => {
    fetchCalendarEvents.mockResolvedValue(feed)
    renderPage()
    await screen.findByText('Yahoo Finance')
    fireEvent.click(screen.getByRole('button', { name: 'HOLIDAY' }))
    const rows = screen.getAllByRole('row').slice(1)
    expect(rows).toHaveLength(1)
    expect(within(rows[0]).getByText('SGX closed: Exchange holiday')).toBeInTheDocument()
  })

  it('does not colour an estimate like a confirmed date', async () => {
    fetchCalendarEvents.mockResolvedValue(feed)
    renderPage()
    expect((await screen.findByText('EST.')).className).not.toMatch(/emerald/)
    expect(screen.getAllByText('CONFIRMED')[0].className).toMatch(/emerald/)
  })

  it('says the calendar is not connected, with the reason, instead of "no events"', async () => {
    fetchCalendarEvents.mockRejectedValue(new Error('API error 502'))
    renderPage()
    expect(await screen.findByText(/API error 502/)).toBeInTheDocument()
    expect(screen.queryByText(/No .*events/i)).toBeNull()
  })
})
