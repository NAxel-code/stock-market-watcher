import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { isSupabaseConfigured, supabase } from '@/lib/supabase'
import {
  AUTH_TOKEN_KEY,
  addCloudWatchlistTicker,
  ensureClientWorkspaceId,
  fetchAlerts,
  fetchCloudWatchlist,
  fetchCurrentUser,
  fetchDefaultWatchlist,
  fetchTriggeredAlerts,
  removeCloudWatchlistTicker,
  syncCloudWatchlist,
} from '@/lib/api'
import type { PriceAlert, UserRole } from '@/types/stock'
import type { DisplayCurrency } from '@/lib/currency'
import type { Language } from '@/lib/i18n'
import { DEFAULT_LAYER, type Layer } from '@/lib/markets'

export type TimezoneMode = 'LOCAL' | 'WIB' | 'SGT' | 'EST' | 'UTC'
export type StreamConnectionStatus = 'connecting' | 'live' | 'polling'

export interface UserProfile {
  id: string
  email?: string
  display_name?: string | null
  role?: UserRole
}

interface UIStore {
  user: UserProfile | null
  setUser: (user: UserProfile | null) => void
  setAuthSession: (token: string | null, user: UserProfile | null) => Promise<void>
  refreshUserProfile: () => Promise<void>
  watchlist: string[]
  addToWatchlist: (ticker: string) => Promise<void> | void
  removeFromWatchlist: (ticker: string) => Promise<void> | void
  /** True once this browser has been given the API's default list, so an emptied watchlist stays empty. */
  watchlistSeeded: boolean
  resetToDefaultWatchlist: () => Promise<void>
  isInWatchlist: (ticker: string) => boolean
  syncWatchlistWithCloud: () => Promise<void>
  syncAlertsWithCloud: () => Promise<void>
  alerts: PriceAlert[]
  triggeredAlerts: PriceAlert[]
  setAlerts: (alerts: PriceAlert[]) => void
  setTriggeredAlerts: (alerts: PriceAlert[]) => void
  addTriggeredAlert: (alert: PriceAlert) => void
  addAlert: (alert: PriceAlert) => void
  removeAlert: (alertId: string) => void
  streamStatus: StreamConnectionStatus
  setStreamStatus: (status: StreamConnectionStatus) => void
  lastStreamTickAt: string | null
  setLastStreamTickAt: (ts: string | null) => void
  sidebarOpen: boolean
  setSidebarOpen: (open: boolean) => void
  isTutorialOpen: boolean
  openTutorial: () => void
  closeTutorial: () => void
  isTourActive: boolean
  startSpotlightTour: () => void
  closeTour: () => void
  displayCurrency: DisplayCurrency
  setDisplayCurrency: (currency: DisplayCurrency) => void
  fxRates: Record<string, number>
  setFXRates: (rates: Record<string, number>) => void
  language: Language
  setLanguage: (language: Language) => void
  timezoneMode: TimezoneMode
  setTimezoneMode: (mode: TimezoneMode) => void
  lastLayer: Layer
  setLastLayer: (layer: Layer) => void
}

export const useUIStore = create<UIStore>()(
  persist(
    (set, get) => ({
      user: null,
      setUser: (user) => {
        set({ user })
        if (user) {
          void get().syncWatchlistWithCloud()
          void get().syncAlertsWithCloud()
        }
      },
      setAuthSession: async (token, user) => {
        if (typeof window !== 'undefined') {
          try {
            if (token) {
              window.localStorage.setItem(AUTH_TOKEN_KEY, token)
            } else {
              window.localStorage.removeItem(AUTH_TOKEN_KEY)
            }
          } catch {
            // Ignore storage errors
          }
        }
        // S6: the role is never taken from the caller; only /auth/me sets it (refreshUserProfile)
        set({ user: user ? { ...user, role: undefined } : null })
        if (user && token) {
          await Promise.all([get().refreshUserProfile(), get().syncWatchlistWithCloud(), get().syncAlertsWithCloud()])
        }
      },
      refreshUserProfile: async () => {
        if (typeof window === 'undefined') return
        let token: string | null = null
        try {
          token = window.localStorage.getItem(AUTH_TOKEN_KEY)
        } catch {
          return
        }
        if (!token) {
          if (get().user) set({ user: null })
          return
        }
        try {
          const me = await fetchCurrentUser()
          set({ user: { id: me.id, email: me.email, display_name: me.display_name, role: me.role ?? 'user' } })
        } catch (err) {
          // Expired/invalid token: drop the session so stale admin UI never lingers.
          if (err instanceof Error && /token|authenticat|not found/i.test(err.message)) {
            await get().setAuthSession(null, null)
          }
        }
      },
      // S4: the default list is served by the API (/watchlist/default), never typed in here
      watchlist: [],
      watchlistSeeded: false,
      resetToDefaultWatchlist: async () => {
        const served = await fetchDefaultWatchlist()
        // Anything added while the list was loading stays: the default list must not overwrite it.
        const tickers = Array.from(new Set([...served, ...get().watchlist]))
        set({ watchlist: tickers, watchlistSeeded: true })
        if (typeof window !== 'undefined') {
          ensureClientWorkspaceId()
          void syncCloudWatchlist(tickers).catch(() => {})
        }
      },
      addToWatchlist: (ticker) => {
        const current = get().watchlist
        if (current.includes(ticker)) return

        const updated = [...current, ticker]
        set({ watchlist: updated })

        if (typeof window !== 'undefined') {
          ensureClientWorkspaceId()
          void addCloudWatchlistTicker(ticker).catch(() => {})
        }

        const user = get().user
        if (user && isSupabaseConfigured) {
          supabase
            .from('watchlists')
            .upsert({ user_id: user.id, ticker })
            .then()
        }
      },
      removeFromWatchlist: (ticker) => {
        const updated = get().watchlist.filter((t) => t !== ticker)
        set({ watchlist: updated })

        if (typeof window !== 'undefined') {
          ensureClientWorkspaceId()
          void removeCloudWatchlistTicker(ticker).catch(() => {})
        }

        const user = get().user
        if (user && isSupabaseConfigured) {
          supabase
            .from('watchlists')
            .delete()
            .match({ user_id: user.id, ticker })
            .then()
        }
      },
      isInWatchlist: (ticker) => get().watchlist.includes(ticker),
      syncWatchlistWithCloud: async () => {
        if (typeof window !== 'undefined') {
          ensureClientWorkspaceId()
        }
        try {
          const cloudState = await fetchCloudWatchlist()
          if (cloudState && cloudState.tickers.length > 0) {
            const merged = Array.from(new Set([...cloudState.tickers, ...get().watchlist]))
            set({ watchlist: merged })
            if (merged.length > cloudState.tickers.length) {
              await syncCloudWatchlist(merged).catch(() => {})
            }
          } else if (get().watchlist.length === 0 && !get().watchlistSeeded) {
            await get().resetToDefaultWatchlist()
          } else {
            await syncCloudWatchlist(get().watchlist).catch(() => {})
          }
        } catch {
          // Offline / test environment fallback
        }

        const user = get().user
        if (!user || !isSupabaseConfigured) return

        try {
          const { data, error } = await supabase
            .from('watchlists')
            .select('ticker')
            .eq('user_id', user.id)

          if (!error && data && data.length > 0) {
            const cloudTickers = data.map((d) => d.ticker)
            const merged = Array.from(new Set([...get().watchlist, ...cloudTickers]))
            set({ watchlist: merged })
          }
        } catch {
          // Fallback silently to local watchlist
        }
      },
      syncAlertsWithCloud: async () => {
        try {
          const [allAlerts, triggered] = await Promise.all([
            fetchAlerts(),
            fetchTriggeredAlerts(),
          ])
          set({ alerts: allAlerts, triggeredAlerts: triggered })
        } catch {
          // Offline fallback
        }
      },
      alerts: [],
      triggeredAlerts: [],
      setAlerts: (alerts) => set({ alerts }),
      setTriggeredAlerts: (triggeredAlerts) => set({ triggeredAlerts }),
      addTriggeredAlert: (alert) =>
        set((state) => ({
          triggeredAlerts: [alert, ...state.triggeredAlerts.filter((a) => a.id !== alert.id)].slice(0, 50),
          alerts: state.alerts.map((a) => (a.id === alert.id ? { ...a, ...alert, is_active: false } : a)),
        })),
      addAlert: (alert) =>
        set((state) => ({
          alerts: [...state.alerts.filter((a) => a.id !== alert.id), alert],
        })),
      removeAlert: (alertId) =>
        set((state) => ({
          alerts: state.alerts.filter((a) => a.id !== alertId),
        })),
      streamStatus: 'polling',
      setStreamStatus: (streamStatus) => set({ streamStatus }),
      lastStreamTickAt: null,
      setLastStreamTickAt: (lastStreamTickAt) => set({ lastStreamTickAt }),
      sidebarOpen: false,
      setSidebarOpen: (open) => set({ sidebarOpen: open }),
      isTutorialOpen: false,
      openTutorial: () => set({ isTutorialOpen: true, isTourActive: false }),
      closeTutorial: () => set({ isTutorialOpen: false }),
      isTourActive: false,
      startSpotlightTour: () => set({ isTourActive: true, isTutorialOpen: false }),
      closeTour: () => set({ isTourActive: false }),
      displayCurrency: 'NATIVE',
      setDisplayCurrency: (displayCurrency) => set({ displayCurrency }),
      // S1: the API's latest FX snapshot, replaced whole (a pair that drops out is not kept from an older one)
      fxRates: {},
      setFXRates: (fxRates) => set({ fxRates }),
      language: 'en',
      setLanguage: (language) => set({ language }),
      timezoneMode: 'LOCAL',
      setTimezoneMode: (timezoneMode) => set({ timezoneMode }),
      lastLayer: DEFAULT_LAYER,
      setLastLayer: (lastLayer) => set({ lastLayer }),
    }),
    {
      name: 'stockpulse-ui-store',
      partialize: (state) => ({
        // S6: the role is not kept in browser storage; it is read from /auth/me on every load
        user: state.user ? { ...state.user, role: undefined } : null,
        watchlist: state.watchlist,
        watchlistSeeded: state.watchlistSeeded,
        alerts: state.alerts,
        triggeredAlerts: state.triggeredAlerts,
        sidebarOpen: state.sidebarOpen,
        displayCurrency: state.displayCurrency,
        language: state.language,
        timezoneMode: state.timezoneMode,
        lastLayer: state.lastLayer,
      }),
    }
  )
)

/** True only when /auth/me said this account is admin in this page load (missing role → not admin). */
export const selectIsAdmin = (state: { user: UserProfile | null }): boolean => state.user?.role === 'admin'
