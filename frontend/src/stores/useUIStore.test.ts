import { describe, it, expect, beforeEach, vi } from 'vitest'
import { useUIStore } from './useUIStore'
import * as api from '@/lib/api'

describe('useUIStore zustand store', () => {
  beforeEach(() => {
    // Reset store state
    useUIStore.setState({
      watchlist: ['AAPL', 'MSFT', 'TSLA', 'NVDA', 'GOOGL', 'BBCA.JK', 'TLKM.JK', 'GOTO.JK'],
      sidebarOpen: false,
    })
  })

  it('initializes with default watchlist', () => {
    const state = useUIStore.getState()
    expect(state.watchlist).toHaveLength(8)
    expect(state.watchlist).toContain('AAPL')
    expect(state.watchlist).toContain('BBCA.JK')
  })

  it('adds ticker to watchlist without duplicating', () => {
    useUIStore.getState().addToWatchlist('AMZN')
    expect(useUIStore.getState().watchlist).toContain('AMZN')
    expect(useUIStore.getState().watchlist).toHaveLength(9)

    // Attempt duplicate add
    useUIStore.getState().addToWatchlist('AMZN')
    expect(useUIStore.getState().watchlist).toHaveLength(9)
  })

  it('removes ticker from watchlist', () => {
    useUIStore.getState().removeFromWatchlist('AAPL')
    expect(useUIStore.getState().watchlist).not.toContain('AAPL')
    expect(useUIStore.getState().watchlist).toHaveLength(7)
  })

  it('checks isInWatchlist accurately', () => {
    expect(useUIStore.getState().isInWatchlist('MSFT')).toBe(true)
    expect(useUIStore.getState().isInWatchlist('NON_EXISTENT')).toBe(false)
  })

  it('updates sidebar open state', () => {
    expect(useUIStore.getState().sidebarOpen).toBe(false)
    useUIStore.getState().setSidebarOpen(true)
    expect(useUIStore.getState().sidebarOpen).toBe(true)
  })

  it('S4: resets the watchlist to the list the API serves', async () => {
    const served = ['NVDA', 'D05.SI', 'BMRI.JK']
    const spy = vi.spyOn(api, 'fetchDefaultWatchlist').mockResolvedValue(served)
    vi.spyOn(api, 'syncCloudWatchlist').mockResolvedValue({ owner_id: 'x', tickers: served, items: [] })
    // Its one caller is the first-visit seed, which runs on an empty list.
    useUIStore.setState({ watchlist: [], watchlistSeeded: false })
    await useUIStore.getState().resetToDefaultWatchlist()
    expect(spy).toHaveBeenCalledOnce()
    expect(useUIStore.getState().watchlist).toEqual(served)
    expect(useUIStore.getState().watchlistSeeded).toBe(true)
    vi.restoreAllMocks()
  })

  it('keeps a ticker added while the default list was still loading', async () => {
    let serve: (v: string[]) => void = () => {}
    vi.spyOn(api, 'fetchDefaultWatchlist').mockImplementation(() => new Promise((resolve) => { serve = resolve }))
    vi.spyOn(api, 'syncCloudWatchlist').mockResolvedValue({ owner_id: 'x', tickers: [], items: [] })
    vi.spyOn(api, 'addCloudWatchlistTicker').mockResolvedValue(undefined as never)
    useUIStore.setState({ watchlist: [], watchlistSeeded: false })

    const seeding = useUIStore.getState().resetToDefaultWatchlist()
    useUIStore.getState().addToWatchlist('KO')
    serve(['AAPL', 'D05.SI'])
    await seeding

    expect(useUIStore.getState().watchlist).toEqual(['AAPL', 'D05.SI', 'KO'])
    vi.restoreAllMocks()
  })

  it('S4: seeds a new browser from the API once; an emptied watchlist is not refilled', async () => {
    const served = ['AAPL', 'D05.SI']
    vi.spyOn(api, 'fetchCloudWatchlist').mockResolvedValue({ owner_id: 'x', tickers: [], items: [] })
    vi.spyOn(api, 'syncCloudWatchlist').mockResolvedValue({ owner_id: 'x', tickers: [], items: [] })
    const fetchDefault = vi.spyOn(api, 'fetchDefaultWatchlist').mockResolvedValue(served)

    useUIStore.setState({ watchlist: [], watchlistSeeded: false })
    await useUIStore.getState().syncWatchlistWithCloud()
    expect(useUIStore.getState().watchlist).toEqual(served)

    useUIStore.setState({ watchlist: [] })
    await useUIStore.getState().syncWatchlistWithCloud()
    expect(useUIStore.getState().watchlist).toEqual([])
    expect(fetchDefault).toHaveBeenCalledOnce()
    vi.restoreAllMocks()
  })

  it('manages tutorial modal and spotlight tour states seamlessly', () => {
    // Initial states should be false
    expect(useUIStore.getState().isTutorialOpen).toBe(false)
    expect(useUIStore.getState().isTourActive).toBe(false)

    // Open tutorial modal
    useUIStore.getState().openTutorial()
    expect(useUIStore.getState().isTutorialOpen).toBe(true)
    expect(useUIStore.getState().isTourActive).toBe(false)

    // Start tour closes modal and starts tour
    useUIStore.getState().startSpotlightTour()
    expect(useUIStore.getState().isTutorialOpen).toBe(false)
    expect(useUIStore.getState().isTourActive).toBe(true)

    // Close tour
    useUIStore.getState().closeTour()
    expect(useUIStore.getState().isTourActive).toBe(false)

    // Close tutorial
    useUIStore.getState().openTutorial()
    expect(useUIStore.getState().isTutorialOpen).toBe(true)
    useUIStore.getState().closeTutorial()
    expect(useUIStore.getState().isTutorialOpen).toBe(false)
  })

  it('manages display currency and fx rates', () => {
    expect(useUIStore.getState().displayCurrency).toBe('NATIVE')
    useUIStore.getState().setDisplayCurrency('SGD')
    expect(useUIStore.getState().displayCurrency).toBe('SGD')

    useUIStore.getState().setFXRates({ 'USD/SGD': 1.348 })
    expect(useUIStore.getState().fxRates['USD/SGD']).toBe(1.348)
  })
})

describe('S6: role comes from /auth/me, not browser storage', () => {
  it('does not write the role to browser storage', () => {
    const partialize = useUIStore.persist.getOptions().partialize!
    const saved = partialize({ ...useUIStore.getState(), user: { id: 'a1', email: 'a@x.test', role: 'admin' } }) as {
      user: { role?: string } | null
    }
    expect(saved.user).not.toBeNull()
    expect(saved.user?.role).toBeUndefined()
  })
})
