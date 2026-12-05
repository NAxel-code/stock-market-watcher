'use client'

import { usePathname } from 'next/navigation'
import { getTickerMarket, layerFromPathname, marketToLayer, type Layer, type LayerPage } from '@/lib/markets'
import { useUIStore } from '@/stores/useUIStore'

export interface ActiveLayer {
  /** Layer in the URL, or null outside `/[layer]/…`. */
  layer: Layer | null
  page: LayerPage | null
  /** Layer to light up in the header (stock pages light up their own market). */
  highlight: Layer | null
  /** Layer the page tabs should point to. */
  navLayer: Layer
}

export function useActiveLayer(): ActiveLayer {
  const pathname = usePathname() ?? '/'
  const lastLayer = useUIStore((s) => s.lastLayer)
  const { layer, page } = layerFromPathname(pathname)

  if (layer) return { layer, page, highlight: layer, navLayer: layer }

  const stockMatch = pathname.match(/^\/stocks\/([^/]+)/)
  if (stockMatch) {
    const market = getTickerMarket(decodeURIComponent(stockMatch[1]))
    const highlight = market ? marketToLayer(market) : 'global'
    return { layer: null, page: null, highlight, navLayer: highlight }
  }

  return { layer: null, page: null, highlight: null, navLayer: lastLayer }
}
