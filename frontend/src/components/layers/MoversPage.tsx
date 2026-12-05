'use client'

import { ErrorState, LayerHeader, LoadingRows, Panel, StockTable } from '@/components/layers/shared'
import { useMovers } from '@/hooks/useLayerData'
import type { Layer } from '@/lib/markets'
import { useUIStore } from '@/stores/useUIStore'

export function MoversPage({ layer }: { layer: Layer }) {
  const language = useUIStore((s) => s.language)
  const isId = language === 'id'
  const { data, isLoading, isError, refetch } = useMovers(layer)
  const showMarket = layer === 'global'

  const sections = [
    { key: 'gainers', title: isId ? 'Kenaikan terbesar' : 'Top gainers', rows: data?.gainers ?? [], volume: false },
    { key: 'losers', title: isId ? 'Penurunan terbesar' : 'Top losers', rows: data?.losers ?? [], volume: false },
    { key: 'active', title: isId ? 'Paling aktif' : 'Most active', rows: data?.most_active ?? [], volume: true },
  ]

  return (
    <div className="space-y-5 pb-16">
      <LayerHeader
        layer={layer}
        title={isId ? 'Penggerak pasar' : 'Movers'}
        right={
          data && (
            <span className="text-xs text-[#71717a]">
              {isId ? `${data.universe_size} saham dipantau` : `${data.universe_size} names tracked`}
            </span>
          )
        }
      />

      {isError ? (
        <ErrorState onRetry={() => refetch()} />
      ) : (
        <div className="grid gap-4 xl:grid-cols-2">
          {sections.map((s) => (
            <Panel key={s.key} title={s.title} className={s.key === 'active' ? 'xl:col-span-2' : undefined}>
              {isLoading ? (
                <LoadingRows />
              ) : (
                <StockTable
                  rows={s.rows}
                  showMarket={showMarket}
                  showVolume={s.volume}
                  emptyText={isId ? 'Tidak ada saham di kategori ini hari ini.' : 'No names in this group today.'}
                />
              )}
            </Panel>
          ))}
        </div>
      )}
    </div>
  )
}
