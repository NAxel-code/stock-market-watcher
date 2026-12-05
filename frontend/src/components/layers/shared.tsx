'use client'

import type { ReactNode } from 'react'
import Link from 'next/link'
import { AlertTriangle, RefreshCw } from 'lucide-react'
import { formatCurrency, formatMarketCap } from '@/lib/formatters'
import { MARKET_META, layerToMarket, type Layer, type Market } from '@/lib/markets'
import type { Language } from '@/lib/i18n'
import type { LayerStockRow } from '@/types/stock'
import { useUIStore } from '@/stores/useUIStore'
import { cn } from '@/lib/utils'

/** "Market workspace · IDX (BEI) · prices in IDR" / "Global · US + SGX + IDX". */
export function layerEyebrow(layer: Layer, language: Language): string {
  const market = layerToMarket(layer)
  if (!market) return language === 'id' ? 'Global · gabungan US + SGX + IDX' : 'Global · US + SGX + IDX combined'
  const meta = MARKET_META[market]
  return language === 'id'
    ? `Pasar ${meta.exchange} · harga dalam ${meta.currency}`
    : `Market workspace · ${meta.exchange} · prices in ${meta.currency}`
}

export function LayerHeader({
  layer,
  title,
  eyebrow,
  right,
  children,
}: {
  layer: Layer
  title: ReactNode
  eyebrow?: string
  right?: ReactNode
  children?: ReactNode
}) {
  const language = useUIStore((s) => s.language)
  return (
    <header className="space-y-3 pb-1">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="text-xs text-[#71717a]">{eyebrow ?? layerEyebrow(layer, language)}</div>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-[#f4f4f5] sm:text-3xl">{title}</h1>
        </div>
        {right && <div className="flex flex-wrap items-center gap-2">{right}</div>}
      </div>
      {children}
    </header>
  )
}

export function Panel({
  title,
  eyebrow,
  right,
  children,
  className,
}: {
  title?: ReactNode
  eyebrow?: ReactNode
  right?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={cn('rounded-lg border border-[#1f1f23] bg-[#0c0c0f] p-4', className)}>
      {(title || eyebrow || right) && (
        <div className="mb-3 flex items-end justify-between gap-3">
          <div>
            {eyebrow && <div className="text-xs text-[#71717a]">{eyebrow}</div>}
            {title && <h2 className="text-[15px] font-semibold text-[#f4f4f5]">{title}</h2>}
          </div>
          {right}
        </div>
      )}
      {children}
    </section>
  )
}

export function MarketBadge({ market }: { market: Market }) {
  return (
    <span className="rounded border border-[#27272a] px-1 font-mono text-[10px] font-semibold text-[#a1a1aa]">
      {market}
    </span>
  )
}

/** Honest placeholder for data without a free live source. */
export function NotConnected({ note }: { note?: string }) {
  const language = useUIStore((s) => s.language)
  return (
    <span className="inline-flex items-center gap-1.5 rounded border border-[#27272a] px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase text-[#71717a]">
      {language === 'id' ? 'Belum terhubung' : 'Not connected'}
      {note && <span className="normal-case">· {note}</span>}
    </span>
  )
}

export function Segmented<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T
  options: { value: T; label: string }[]
  onChange: (v: T) => void
  label: string
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex rounded-lg border border-[#222226] p-0.5 text-[13px]">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            'whitespace-nowrap rounded-md px-2.5 py-1 font-medium transition-colors',
            value === o.value ? 'bg-[#f4f4f5] text-[#09090b]' : 'text-[#a1a1aa] hover:text-[#f4f4f5]'
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Change({ value, className }: { value: number | null | undefined; className?: string }) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return <span className={cn('font-mono text-[#52525b]', className)}>—</span>
  }
  return (
    <span
      className={cn(
        'font-mono tabular-nums',
        value > 0 ? 'text-[#00e599]' : value < 0 ? 'text-[#ff3b56]' : 'text-[#a1a1aa]',
        className
      )}
    >
      {value > 0 ? '+' : ''}
      {value.toFixed(2)}%
    </span>
  )
}

export function RangeBar({ position }: { position: number | null | undefined }) {
  if (position === null || position === undefined) return <span className="text-[#52525b]">—</span>
  const pct = Math.round(Math.max(0, Math.min(1, position)) * 100)
  return (
    <span className="inline-flex items-center gap-2">
      <span className="relative h-1 w-16 rounded-full bg-[#27272a]">
        <span className="absolute -top-1 h-3 w-0.5 rounded bg-[#f4f4f5]" style={{ left: `${pct}%` }} />
      </span>
      <span className="w-8 text-right font-mono text-[11px] tabular-nums text-[#71717a]">{pct}%</span>
    </span>
  )
}

export function LoadingRows({ rows = 6 }: { rows?: number }) {
  return (
    <div className="space-y-2" aria-busy="true">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-7 animate-pulse rounded bg-[#141418]" />
      ))}
    </div>
  )
}

export function ErrorState({ onRetry }: { onRetry: () => void }) {
  const language = useUIStore((s) => s.language)
  return (
    <div className="flex flex-col items-center gap-3 py-10 text-center text-sm text-[#a1a1aa]">
      <AlertTriangle className="h-5 w-5 text-[#ffb800]" />
      <p>{language === 'id' ? 'Data live gagal dimuat.' : 'Live data could not be loaded.'}</p>
      <button
        type="button"
        onClick={onRetry}
        className="inline-flex items-center gap-1.5 rounded-md border border-[#27272a] px-3 py-1 text-xs hover:text-[#f4f4f5]"
      >
        <RefreshCw className="h-3.5 w-3.5" /> {language === 'id' ? 'Coba lagi' : 'Retry'}
      </button>
    </div>
  )
}

/** Dense hairline table of stock rows. */
export function StockTable({
  rows,
  showMarket = false,
  showVolume = false,
  emptyText,
}: {
  rows: LayerStockRow[]
  showMarket?: boolean
  showVolume?: boolean
  emptyText?: string
}) {
  const language = useUIStore((s) => s.language)
  const isId = language === 'id'
  if (rows.length === 0) {
    return <p className="py-6 text-center text-sm text-[#71717a]">{emptyText ?? (isId ? 'Tidak ada data.' : 'Nothing to show.')}</p>
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-[13px]">
        <thead>
          <tr className="border-b border-[#1f1f23] text-left text-xs text-[#71717a]">
            <th className="py-2 pr-3 font-normal">{isId ? 'Kode' : 'Symbol'}</th>
            <th className="py-2 pr-3 font-normal">{isId ? 'Nama' : 'Name'}</th>
            <th className="py-2 pr-3 text-right font-normal">{isId ? 'Harga' : 'Last'}</th>
            <th className="py-2 pr-3 text-right font-normal">1D</th>
            {showVolume ? (
              <th className="py-2 pr-3 text-right font-normal">{isId ? 'Volume' : 'Volume'}</th>
            ) : (
              <th className="py-2 pr-3 text-right font-normal">{isId ? 'Kap. pasar' : 'Mkt cap'}</th>
            )}
            <th className="py-2 font-normal">{isId ? 'Rentang 52 minggu' : '52-week range'}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.ticker} className="border-b border-[#16161a] last:border-0 hover:bg-[#111114]">
              <td className="py-2 pr-3">
                <span className="flex items-center gap-1.5">
                  <Link href={`/stocks/${encodeURIComponent(r.ticker)}`} className="font-mono font-semibold text-[#f4f4f5] hover:underline">
                    {r.ticker.replace(/\.(JK|SI)$/, '')}
                  </Link>
                  {showMarket && <MarketBadge market={r.market} />}
                </span>
              </td>
              <td className="max-w-[220px] truncate py-2 pr-3 text-[#a1a1aa]">{r.name}</td>
              <td className="py-2 pr-3 text-right font-mono tabular-nums text-[#e4e4e7]">{formatCurrency(r.price, r.currency)}</td>
              <td className="py-2 pr-3 text-right">
                <Change value={r.change_percent} />
              </td>
              <td className="py-2 pr-3 text-right font-mono tabular-nums text-[#a1a1aa]">
                {showVolume
                  ? r.volume
                    ? new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 }).format(r.volume)
                    : '—'
                  : r.market_cap
                  ? formatMarketCap(r.market_cap, r.currency)
                  : '—'}
              </td>
              <td className="py-2">
                <RangeBar position={r.fifty_two_week_position} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
