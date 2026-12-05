'use client'

import Link from 'next/link'
import { BarChart2, Briefcase, List, Search, TrendingUp } from 'lucide-react'
import { StockPulseLogo } from '@/components/ui/StockPulseLogo'
import { SearchCommand } from '@/components/features/SearchCommand'
import { SessionDot } from '@/components/features/SessionBar'
import { TutorialModal } from '@/components/features/TutorialModal'
import { SpotlightTour } from '@/components/features/SpotlightTour'
import { AccountMenu } from '@/components/layout/AccountMenu'
import { LayerPills } from '@/components/layout/LayerPills'
import { PageTabs } from '@/components/layout/PageTabs'
import { useActiveLayer } from '@/hooks/useActiveLayer'
import { MARKETS, layerHref, layerToMarket, type LayerPage } from '@/lib/markets'
import { getTranslation } from '@/lib/i18n'
import { useUIStore } from '@/stores/useUIStore'
import { cn } from '@/lib/utils'

export function Navbar() {
  const { isTutorialOpen, isTourActive, closeTutorial, startSpotlightTour, closeTour, language } = useUIStore()
  const { page, navLayer } = useActiveLayer()
  const market = layerToMarket(navLayer)

  const mobileLinks: { page: LayerPage; label: string; Icon: typeof BarChart2 }[] = [
    { page: 'overview', label: getTranslation('overview', language), Icon: BarChart2 },
    { page: 'movers', label: getTranslation('movers', language), Icon: TrendingUp },
    { page: 'portfolio', label: getTranslation('portfolio', language), Icon: Briefcase },
    { page: 'watchlist', label: getTranslation('watchlist', language), Icon: List },
  ]

  return (
    <header className="sticky top-0 z-50 border-b border-[#222226] bg-[#09090b]/95 backdrop-blur-md">
      {/* Row 1: logo · search · market layer · account */}
      <div className="border-b border-[#18181b]">
        <div className="container mx-auto flex h-14 max-w-7xl items-center gap-3 px-3 sm:px-4">
          <Link href={layerHref(navLayer)} className="group flex shrink-0 items-center gap-2">
            <StockPulseLogo size={22} className="transition-transform group-hover:scale-105" />
            <span className="hidden text-[15px] font-semibold tracking-tight text-[#f4f4f5] sm:inline">StockPulse</span>
          </Link>

          <div id="tour-search-command" className="min-w-0 flex-1 sm:max-w-xs">
            <SearchCommand />
          </div>

          <LayerPills className="ml-auto" />
          <AccountMenu />
        </div>
      </div>

      {/* Row 2: pages of the active layer · session status */}
      <div className="container mx-auto flex max-w-7xl items-center gap-4 px-3 sm:px-4">
        <PageTabs />
        <div id="tour-market-status" className="ml-auto hidden shrink-0 items-center gap-3 md:flex">
          {market ? <SessionDot market={market} /> : MARKETS.map((m) => <SessionDot key={m} market={m} showName />)}
        </div>
      </div>

      {/* Mobile bottom navigation */}
      <nav className="fixed bottom-0 left-0 right-0 z-50 border-t border-[#222226] bg-[#09090b]/95 backdrop-blur-md md:hidden">
        <div className="grid h-14 grid-cols-5 items-center px-1">
          {mobileLinks.map(({ page: p, label, Icon }) => (
            <Link
              key={p}
              href={layerHref(navLayer, p)}
              className={cn(
                'flex min-h-[48px] flex-col items-center justify-center gap-0.5 py-1 text-[10px] font-medium transition-colors',
                page === p ? 'font-semibold text-[#f4f4f5]' : 'text-[#71717a] hover:text-[#f4f4f5]'
              )}
            >
              <Icon className="h-4 w-4" />
              <span>{label}</span>
            </Link>
          ))}
          <button
            type="button"
            onClick={() => window.dispatchEvent(new CustomEvent('stockpulse:open-search'))}
            className="flex min-h-[48px] flex-col items-center justify-center gap-0.5 py-1 text-[10px] font-medium text-[#71717a] transition-colors hover:text-[#f4f4f5]"
            aria-label="Open search"
          >
            <Search className="h-4 w-4" />
            <span>{getTranslation('search', language)}</span>
          </button>
        </div>
      </nav>

      <TutorialModal isOpen={isTutorialOpen} onClose={closeTutorial} onStartSpotlightTour={startSpotlightTour} />
      <SpotlightTour isActive={isTourActive} onClose={closeTour} />
    </header>
  )
}
