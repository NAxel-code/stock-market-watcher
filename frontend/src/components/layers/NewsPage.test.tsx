import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { NewsFeedResponse } from '@/types/stock'

const fetchNewsFeed = vi.fn()
vi.mock('@/lib/api', () => ({ fetchNewsFeed: (...a: unknown[]) => fetchNewsFeed(...a) }))

import { useUIStore } from '@/stores/useUIStore'
import { NewsPage } from './NewsPage'

const feed = (over: Partial<NewsFeedResponse> = {}): NewsFeedResponse => ({
  as_of: '2026-12-08T09:00:00+00:00',
  lens: 'ALL',
  market: 'SGX',
  count: 1,
  articles: [{
    title: 'STI ends higher', link: 'https://x/1', source: 'The Business Times', published_at: '2026-12-08T08:00:00+00:00',
    published_display: '08 Dec · 16:00 SGT', tags: ['MARKETS'], market: 'SGX',
  }],
  unavailable_feeds: [],
  ...over,
})

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <NewsPage layer="sgx" />
    </QueryClientProvider>
  )
}

describe('NewsPage (Stage 4, page 5)', () => {
  beforeEach(() => {
    fetchNewsFeed.mockReset()
    useUIStore.setState({ language: 'en' })
  })

  it('names the feeds that did not answer', async () => {
    fetchNewsFeed.mockResolvedValue(feed({ unavailable_feeds: [{ source: 'CNA', market: 'SGX', reason: 'HTTP 503' }] }))
    renderPage()
    expect(await screen.findByText('STI ends higher')).toBeInTheDocument()
    expect(screen.getByText(/Not connected · CNA \(HTTP 503\)/)).toBeInTheDocument()
  })

  it('says so when a lens has no headlines', async () => {
    fetchNewsFeed.mockResolvedValue(feed({ count: 0, articles: [] }))
    renderPage()
    expect(await screen.findByText('No headlines for this topic right now.')).toBeInTheDocument()
  })

  it('gives the reason when the request fails', async () => {
    fetchNewsFeed.mockRejectedValue(new Error('API error 502'))
    renderPage()
    expect(await screen.findByText(/Not connected · API error 502/)).toBeInTheDocument()
  })

  it('does not name sources the page has not been sent', () => {
    fetchNewsFeed.mockReturnValue(new Promise(() => {}))
    renderPage()
    expect(screen.queryByText(/CNBC|Google News|Yahoo Finance/)).toBeNull()
  })
})
