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
import { squarify } from '@/lib/treemap'

type Mode = '1D' | 'HIGH'

// A metric the API did not send (e.g. no 52-week high) gets the neutral tone, not the tone of 0%.
function tileTone(metric: number | null | undefined): string {
  if (metric === null || metric === undefined) return 'bg-[#121215] border-[#222226]'
  if (metric >= 3) return 'bg-emerald-950/45 border-emerald-800/50'
  if (metric >= 0) return 'bg-[#121215] border-[#222226]'
  if (metric <= -10) return 'bg-red-950/45 border-red-900/50'
  return 'bg-red-950/20 border-red-900/35'
}

/** Width / height of each market's map box; the layout uses the same ratio so tiles come out near square. */
const ASPECT = 2

function metricOf(r: LayerStockRow, mode: Mode): number | null | undefined {
  return mode === '1D' ? r.change_percent : r.distance_from_52w_high
}

function metricText(v: number | null | undefined): string {
  return v === null || v === undefined ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(2)}%`
}

/**
 * P7: tiles sized by market cap (squarified treemap), in the market's own listing currency. A name the
 * source sent no market cap for is listed under the map, not drawn at a guessed size.
 */
function Tiles({
  rows,
  mode,
  selected,
  onSelect,
  isId,
}: {
  rows: LayerStockRow[]
  mode: Mode
  selected?: string
  onSelect: (t: string) => void
  isId: boolean
}) {
  const tiles = useMemo(() => squarify(rows, (r) => r.market_cap ?? 0, ASPECT), [rows])
  const unsized = rows.filter((r) => !(r.market_cap && r.market_cap > 0))
  if (rows.length === 0) {
    return <p className="py-6 text-center text-sm text-[#71717a]">{isId ? 'Tidak ada data.' : 'Nothing to show.'}</p>
  }
  return (
    <div className="space-y-2">
      {tiles.length > 0 && (
        <div className="relative aspect-[2/1] w-full" data-testid="treemap">
          {tiles.map(({ item: r, x, y, w, h }) => {
            const metric = metricOf(r, mode)
            const label = w >= 0.07 && h >= 0.1
            return (
              <div
                key={r.ticker}
                className="absolute p-px"
                style={{ left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${h * 100}%` }}
              >
                <button
                  type="button"
                  onClick={() => onSelect(r.ticker)}
                  aria-label={`${r.ticker} ${metricText(metric)}`}
                  title={`${r.ticker} · ${r.name} · ${metricText(metric)}`}
                  data-testid={`tile-${r.ticker}`}
                  className={cn(
                    'flex h-full w-full flex-col justify-between overflow-hidden rounded-sm border p-1.5 text-left transition-colors',
                    tileTone(metric),
                    selected === r.ticker ? 'ring-1 ring-inset ring-[#f4f4f5]' : 'hover:border-[#3f3f46]'
                  )}
                >
                  {label && (
                    <span className="truncate font-mono text-xs font-semibold text-[#f4f4f5]">{r.ticker.replace(/\.(JK|SI)$/, '')}</span>
                  )}
                  {label && h >= 0.2 && <Change value={metric} className="text-[11px]" />}
                </button>
              </div>
            )
          })}
        </div>
      )}
      {unsized.length > 0 && (
        <div className="space-y-1">
          <p className="text-[11px] text-[#71717a]">
            {isId ? 'Tanpa kap. pasar dari sumber, jadi tidak di peta:' : 'No market cap from the source, so not on the map:'}
          </p>
          <div className="flex flex-wrap gap-1.5">
            {unsized.map((r) => (
              <button
                key={r.ticker}
                type="button"
                onClick={() => onSelect(r.ticker)}
                data-testid={`unsized-${r.ticker}`}
                className={cn(
                  'rounded-sm border px-2 py-1 font-mono text-xs text-[#e4e4e7]',
                  tileTone(metricOf(r, mode)),
                  selected === r.ticker ? 'ring-1 ring-inset ring-[#f4f4f5]' : 'hover:border-[#3f3f46]'
                )}
              >
                {r.ticker.replace(/\.(JK|SI)$/, '')} <Change value={metricOf(r, mode)} className="text-[11px]" />
              </button>
            ))}
          </div>
        </div>
      )}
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
              <Panel key={m} eyebrow={`${MARKET_META[m].exchange} · ${MARKET_META[m].currency} · ${isId ? 'luas = kap. pasar' : 'area = market cap'}`} title={MARKET_META[m].name[language]}>
                {isLoading ? (
                  <LoadingRows rows={4} />
                ) : (
                  <Tiles rows={byMarket.get(m) ?? []} mode={mode} selected={selected?.ticker} onSelect={setSelectedTicker} isId={isId} />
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
