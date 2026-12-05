'use client'

import Link from 'next/link'
import { useActiveLayer } from '@/hooks/useActiveLayer'
import { LAYERS, LAYER_LABEL, layerHref } from '@/lib/markets'
import { cn } from '@/lib/utils'

/** Global · US · SGX · IDX switcher. Keeps the current page when changing layer. */
export function LayerPills({ className }: { className?: string }) {
  const { page, highlight } = useActiveLayer()

  return (
    <nav
      id="tour-layer-pills"
      aria-label="Market"
      className={cn('flex shrink-0 items-center rounded-lg border border-[#222226] p-0.5', className)}
    >
      {LAYERS.map((layer) => {
        const active = highlight === layer
        return (
          <Link
            key={layer}
            href={layerHref(layer, page ?? 'overview')}
            aria-current={active ? 'page' : undefined}
            className={cn(
              'rounded-md px-2.5 py-1 text-xs font-semibold transition-colors sm:px-3 sm:text-[13px]',
              active ? 'bg-[#f4f4f5] text-[#09090b]' : 'text-[#a1a1aa] hover:text-[#f4f4f5]'
            )}
          >
            {LAYER_LABEL[layer]}
          </Link>
        )
      })}
    </nav>
  )
}
