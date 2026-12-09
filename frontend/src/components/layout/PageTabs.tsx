'use client'

import Link from 'next/link'
import { useActiveLayer } from '@/hooks/useActiveLayer'
import { getTranslation, type TranslationKey } from '@/lib/i18n'
import { LAYER_PAGES, layerHref, type LayerPage } from '@/lib/markets'
import { selectIsAdmin, useUIStore } from '@/stores/useUIStore'
import { cn } from '@/lib/utils'

const PAGE_LABEL_KEY: Record<LayerPage, TranslationKey> = {
  overview: 'overview',
  portfolio: 'portfolio',
  watchlist: 'watchlist',
  movers: 'movers',
  map: 'map',
  sectors: 'sectors',
  screener: 'screener',
  calendar: 'calendar',
  news: 'news',
  macro: 'macro',
  models: 'models',
}

export function PageTabs() {
  const { page, navLayer } = useActiveLayer()
  const language = useUIStore((s) => s.language)
  const isAdmin = useUIStore(selectIsAdmin)
  // A1 / P9: Models is Group-only (Global tab, admins), so it is not offered to anyone else or on a market tab.
  const pages = LAYER_PAGES.filter((p) => p !== 'models' || (isAdmin && navLayer === 'global'))

  return (
    <nav id="tour-page-tabs" aria-label="Pages" className="-mb-px flex min-w-0 items-center overflow-x-auto scrollbar-none">
      {pages.map((p) => {
        const active = page === p
        return (
          <Link
            key={p}
            href={layerHref(navLayer, p)}
            aria-current={active ? 'page' : undefined}
            className={cn(
              'whitespace-nowrap border-b-2 px-2.5 py-2.5 text-[13px] transition-colors',
              active
                ? 'border-[#f4f4f5] font-medium text-[#f4f4f5]'
                : 'border-transparent text-[#71717a] hover:text-[#e4e4e7]'
            )}
          >
            {getTranslation(PAGE_LABEL_KEY[p], language)}
          </Link>
        )
      })}
    </nav>
  )
}
