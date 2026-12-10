import React from 'react'
import { render, act, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'

const fetchStreamTicket = vi.fn()
vi.mock('@/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/api')>()),
  fetchStreamTicket: () => fetchStreamTicket(),
}))

import { AUTH_TOKEN_KEY } from '@/lib/api'
import { useLiveQuoteStream } from './useLiveQuoteStream'
import { useUIStore } from '@/stores/useUIStore'
import type { PriceAlert, StockQuote } from '@/types/stock'

function StreamHarness({ tickers }: { tickers: string[] }) {
  useLiveQuoteStream(tickers, true)
  return null
}

class MockEventSource {
  static latest: MockEventSource | null = null
  static opened = 0
  url: string
  listeners: Record<string, Array<(e: MessageEvent) => void>> = {}
  onopen: (() => void) | null = null
  onerror: (() => void) | null = null
  closed = false

  constructor(url: string) {
    this.url = url
    MockEventSource.latest = this
    MockEventSource.opened += 1
  }

  addEventListener(event: string, cb: (e: MessageEvent) => void) {
    if (!this.listeners[event]) this.listeners[event] = []
    this.listeners[event].push(cb)
  }

  emit(event: string, data: unknown) {
    const evt = { data: JSON.stringify(data) } as MessageEvent
    for (const cb of this.listeners[event] ?? []) {
      cb(evt)
    }
  }

  close() {
    this.closed = true
  }
}

describe('useLiveQuoteStream hook', () => {
  const originalEventSource = globalThis.EventSource

  beforeEach(() => {
    MockEventSource.latest = null
    MockEventSource.opened = 0
    fetchStreamTicket.mockReset()
    fetchStreamTicket.mockResolvedValue({ ticket: 'stream-ticket-1', expires_in: 300 })
    useUIStore.setState({ streamStatus: 'polling', triggeredAlerts: [], alerts: [] })
  })

  afterEach(() => {
    vi.restoreAllMocks()
    globalThis.EventSource = originalEventSource
  })

  it('puts only a stream ticket in the URL, never the login token (A4)', async () => {
    globalThis.EventSource = MockEventSource as unknown as typeof EventSource
    window.localStorage.setItem(AUTH_TOKEN_KEY, 'secret-login-token')
    render(
      <QueryClientProvider client={new QueryClient()}>
        <StreamHarness tickers={['AAPL']} />
      </QueryClientProvider>
    )
    await waitFor(() => expect(MockEventSource.latest).not.toBeNull())
    const url = MockEventSource.latest!.url
    expect(url).toContain('ticket=stream-ticket-1')
    expect(url).not.toContain('secret-login-token')
    expect(url).not.toContain('token=')
    expect(url).not.toContain('workspace_id')
    window.localStorage.removeItem(AUTH_TOKEN_KEY)
  })

  it('opens an anonymous stream when no ticket can be issued', async () => {
    globalThis.EventSource = MockEventSource as unknown as typeof EventSource
    fetchStreamTicket.mockRejectedValue(new Error('401'))
    render(
      <QueryClientProvider client={new QueryClient()}>
        <StreamHarness tickers={['AAPL']} />
      </QueryClientProvider>
    )
    await waitFor(() => expect(MockEventSource.latest).not.toBeNull())
    expect(MockEventSource.latest!.url).not.toContain('ticket=')
  })

  it('hydrates React Query quote cache and triggered alerts from SSE events', async () => {
    globalThis.EventSource = MockEventSource as unknown as typeof EventSource
    const qc = new QueryClient()

    render(
      <QueryClientProvider client={qc}>
        <StreamHarness tickers={['AAPL', 'NVDA']} />
      </QueryClientProvider>
    )

    await waitFor(() => expect(MockEventSource.latest).not.toBeNull())
    expect(MockEventSource.latest?.url).toContain('/api/v1/stream/quotes')

    act(() => {
      MockEventSource.latest?.onopen?.()
      MockEventSource.latest?.emit('snapshot', {
        as_of: '2026-11-26T14:00:00Z',
        quotes: [
          {
            ticker: 'AAPL',
            company_name: 'Apple Inc.',
            current_price: 235.5,
            previous_close: 230.0,
            change: 5.5,
            change_percent: 2.39,
            currency: 'USD',
            is_stale: false,
          },
        ],
        fx_rates: [
          { pair: 'USD/SGD', from_currency: 'USD', to_currency: 'SGD', rate: 1.342, change: 0.001, change_percent: 0.07 },
        ],
      })
      MockEventSource.latest?.emit('alert', {
        alert_id: 'a-1',
        ticker: 'AAPL',
        condition: 'ABOVE',
        target_price: 235.0,
        current_price: 235.5,
        triggered_at: '2026-11-26T14:00:05Z',
        message: 'AAPL crossed ABOVE 235.0',
      })
    })

    const cached = qc.getQueryData<StockQuote>(['stock', 'quote', 'AAPL'])
    expect(cached?.current_price).toBe(235.5)
    expect(useUIStore.getState().streamStatus).toBe('live')
    expect(useUIStore.getState().fxRates['USD/SGD']).toBe(1.342)
    expect(useUIStore.getState().triggeredAlerts).toHaveLength(1)
    expect(useUIStore.getState().triggeredAlerts[0].ticker).toBe('AAPL')
  })

  // CPU2: Vercel bills the server for every second a tab nobody looks at keeps its stream open.
  const setHidden = (hidden: boolean) => {
    vi.spyOn(document, 'hidden', 'get').mockReturnValue(hidden)
    act(() => void document.dispatchEvent(new Event('visibilitychange')))
  }

  const activeAlert: PriceAlert = {
    id: 'a-1',
    ticker: 'AAPL',
    target_price: 250,
    condition: 'ABOVE',
    is_active: true,
    created_at: '2026-12-01T00:00:00Z',
  }

  const renderStream = () => {
    globalThis.EventSource = MockEventSource as unknown as typeof EventSource
    return render(
      <QueryClientProvider client={new QueryClient()}>
        <StreamHarness tickers={['AAPL']} />
      </QueryClientProvider>
    )
  }

  it('closes the stream when the tab is hidden and reopens it when the tab is shown again', async () => {
    renderStream()
    await waitFor(() => expect(MockEventSource.opened).toBe(1))

    setHidden(true)
    expect(MockEventSource.latest!.closed).toBe(true)
    expect(MockEventSource.opened).toBe(1)

    setHidden(false)
    await waitFor(() => expect(MockEventSource.opened).toBe(2))
    expect(MockEventSource.latest!.closed).toBe(false)
  })

  it('opens no stream in a tab that starts hidden, until it is shown', async () => {
    vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
    renderStream()
    await act(async () => {})
    expect(fetchStreamTicket).not.toHaveBeenCalled()
    expect(MockEventSource.opened).toBe(0)

    setHidden(false)
    await waitFor(() => expect(MockEventSource.opened).toBe(1))
  })

  it('opens no stream when the tab is hidden while its ticket is on the way', async () => {
    let deliver: (t: { ticket: string }) => void = () => {}
    fetchStreamTicket.mockReturnValue(new Promise((resolve) => (deliver = resolve)))
    renderStream()
    setHidden(true)
    await act(async () => deliver({ ticket: 'late' }))
    expect(MockEventSource.opened).toBe(0)
  })

  it('keeps the stream of a hidden tab while a price alert is waiting, because the server checks alerts there', async () => {
    useUIStore.setState({ alerts: [activeAlert] })
    renderStream()
    await waitFor(() => expect(MockEventSource.opened).toBe(1))

    setHidden(true)
    expect(MockEventSource.latest!.closed).toBe(false)

    act(() => useUIStore.setState({ alerts: [{ ...activeAlert, is_active: false }] }))
    expect(MockEventSource.latest!.closed).toBe(true)
  })
})
