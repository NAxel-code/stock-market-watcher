'use client'

import { useMemo, useState } from 'react'
import Link from 'next/link'
import { Change, ErrorState, LayerHeader, LoadingRows, Panel, Segmented } from '@/components/layers/shared'
import { useScreener } from '@/hooks/useLayerData'
import { formatCurrency, formatMarketCap } from '@/lib/formatters'
import { MARKETS, MARKET_META, layerToMarket, type Layer, type Market } from '@/lib/markets'
import type { LayerStockRow } from '@/types/stock'
import { useUIStore } from '@/stores/useUIStore'
import { cn } from '@/lib/utils'

type Mode = '1D' | 'HIGH'

function tileTone(metric: number): string {
  if (metric >= 3) return 'bg-emerald-950/45 border-emerald-800/50'
  if (metric >= 0) return 'bg-[#121215] border-[#222226]'
  if (metric <= -10) return 'bg-red-950/45 border-red-900/50'
  return 'bg-red-950/20 border-red-900/35'
}

function Tiles({
  rows,
  mode,
  selected,
  onSelect,
}: {
  rows: LayerStockRow[]
  mode: Mode
  selected?: string
  onSelect: (t: string) => void
}) {
  return (
    <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
      {rows.map((r) => {
        const metric = mode === '1D' ? r.change_percent : r.distance_from_52w_high ?? 0
        return (
          <button
            key={r.ticker}
            type="button"
            onClick={() => onSelect(r.ticker)}
            className={cn(
              'flex min-h-[78px] flex-col justify-between rounded border p-2.5 text-left transition-colors',
              tileTone(metric),
              selected === r.ticker ? 'ring-1 ring-[#f4f4f5]' : 'hover:border-[#3f3f46]'
            )}
          >
            <div>
              <div className="font-mono text-sm font-semibold text-[#f4f4f5]">{r.ticker.replace(/\.(JK|SI)$/, '')}</div>
              <div className="truncate text-[10px] text-[#71717a]">{r.sector}</div>
            </div>
            <Change value={metric} className="text-xs" />
          </button>
        )
      })}
    </div>
  )
}

export function MapPage({ layer }: { layer: Layer }) {
  const language = useUIStore((s) => s.language)
  const isId = language === 'id'
  const [mode, setMode] = useState<Mode>('1D')
  const [selectedTicker, setSelectedTicker] = useState<string | undefined>()
  const { data, isLoading, isError, refetch } = useScreener(layer)

  const byMarket = useMemo(() => {
    const groups = new Map<Market, LayerStockRow[]>()
    for (const r of [...(data?.rows ?? [])].sort((a, b) => (b.market_cap ?? 0) - (a.market_cap ?? 0))) {
      groups.set(r.market, [...(groups.get(r.market) ?? []), r])
    }
    return groups
  }, [data])

  const all = data?.rows ?? []
  const selected = all.find((r) => r.ticker === selectedTicker) ?? all[0]
  const marketTotal = selected
    ? (byMarket.get(selected.market) ?? []).reduce((sum, r) => sum + (r.market_cap ?? 0), 0)
    : 0
  const share = selected?.market_cap && marketTotal > 0 ? ((selected.market_cap / marketTotal) * 100).toFixed(1) : null
  const markets = layerToMarket(layer) ? [layerToMarket(layer) as Market] : [...MARKETS]

  return (
    <div className="space-y-5 pb-16">
      <LayerHeader
        layer={layer}
        title={isId ? 'Peta pasar' : 'Market map'}
        right={
          <Segmented
            label={isId ? 'Ukuran warna' : 'Colour by'}
            value={mode}
            onChange={setMode}
            options={[
              { value: '1D', label: '1D' },
              { value: 'HIGH', label: isId ? 'Dari puncak' : 'From high' },
            ]}
          />
        }
      />

      {isError ? (
        <ErrorState onRetry={() => refetch()} />
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            {markets.map((m) => (
              <Panel key={m} eyebrow={`${MARKET_META[m].exchange} · ${MARKET_META[m].currency}`} title={MARKET_META[m].name[language]}>
                {isLoading ? (
                  <LoadingRows rows={4} />
                ) : (
                  <Tiles rows={byMarket.get(m) ?? []} mode={mode} selected={selected?.ticker} onSelect={setSelectedTicker} />
                )}
              </Panel>
            ))}
          </div>

          <Panel eyebrow={isId ? 'Dipilih' : 'Selected'} title={selected ? `${selected.ticker} · ${selected.name}` : '—'} className="h-fit">
            {selected && (
              <dl className="space-y-0 text-[13px]">
                {[
                  [isId ? 'Harga' : 'Price', formatCurrency(selected.price, selected.currency)],
                  ['1D', <Change key="c" value={selected.change_percent} />],
                  [isId ? 'Dari puncak 52 minggu' : 'From 52-week high', <Change key="h" value={selected.distance_from_52w_high} />],
                  [isId ? 'Kap. pasar' : 'Market cap', selected.market_cap ? formatMarketCap(selected.market_cap, selected.currency) : '—'],
                  [isId ? `Porsi peta ${selected.market}` : `Share of ${selected.market} map`, share ? `${share}%` : '—'],
                ].map(([k, v]) => (
                  <div key={String(k)} className="flex justify-between border-b border-[#16161a] py-2 last:border-0">
                    <dt className="text-[#71717a]">{k}</dt>
                    <dd className="font-mono tabular-nums text-[#e4e4e7]">{v}</dd>
                  </div>
                ))}
                <Link
                  href={`/stocks/${encodeURIComponent(selected.ticker)}`}
                  className="mt-3 block rounded-md bg-[#f4f4f5] py-2 text-center text-[13px] font-semibold text-[#09090b] hover:bg-white"
                >
                  {isId ? 'Buka halaman saham' : 'Open stock page'}
                </Link>
              </dl>
            )}
          </Panel>
        </div>
      )}
    </div>
  )
}
