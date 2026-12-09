'use client'

import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { Trash2, X } from 'lucide-react'
import { toast } from 'sonner'
import { DenoisedCorrelationHeatmap } from '@/components/features/DenoisedCorrelationHeatmap'
import { Change, ErrorState, LayerHeader, LoadingRows, Panel, RangeBar } from '@/components/layers/shared'
import { deleteAlert, fetchBatchQuotes } from '@/lib/api'
import { formatCurrency, getStockCurrency } from '@/lib/formatters'
import { MARKETS, MARKET_META, getTickerMarket, layerToMarket, tickerInLayer, type Layer, type Market } from '@/lib/markets'
import type { StockQuote } from '@/types/stock'
import { useUIStore } from '@/stores/useUIStore'

function WatchRows({ tickers, quotes, onRemove }: { tickers: string[]; quotes: Map<string, StockQuote>; onRemove: (t: string) => void }) {
  // Rows render only once the quotes request answered, so a ticker missing from the answer had no quote from the API.
  const language = useUIStore((s) => s.language)
  const isId = language === 'id'
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[520px] text-[13px]">
        <thead>
          <tr className="border-b border-[#1f1f23] text-left text-xs text-[#71717a]">
            <th className="py-2 pr-3 font-normal">{isId ? 'Kode' : 'Symbol'}</th>
            <th className="py-2 pr-3 font-normal">{isId ? 'Nama' : 'Name'}</th>
            <th className="py-2 pr-3 text-right font-normal">{isId ? 'Harga' : 'Last'}</th>
            <th className="py-2 pr-3 text-right font-normal">1D</th>
            <th className="py-2 pr-3 font-normal">{isId ? 'Rentang 52 minggu' : '52-week range'}</th>
            <th className="py-2 font-normal" />
          </tr>
        </thead>
        <tbody>
          {tickers.map((t) => {
            const q = quotes.get(t.toUpperCase())
            return (
              <tr key={t} className="border-b border-[#16161a] last:border-0 hover:bg-[#111114]">
                <td className="py-2 pr-3">
                  <Link href={`/stocks/${encodeURIComponent(t)}`} className="font-mono font-semibold text-[#f4f4f5] hover:underline">
                    {t.replace(/\.(JK|SI)$/, '')}
                  </Link>
                </td>
                <td className="max-w-[240px] truncate py-2 pr-3 text-[#a1a1aa]">
                  {q ? q.company_name : isId ? 'Belum terhubung · API tidak mengirim kutipan' : 'Not connected · No quote from the API'}
                </td>
                <td className="py-2 pr-3 text-right font-mono tabular-nums text-[#e4e4e7]">
                  {q ? formatCurrency(q.current_price, getStockCurrency(q)) : '—'}
                </td>
                <td className="py-2 pr-3 text-right">
                  <Change value={q?.change_percent} />
                </td>
                <td className="py-2 pr-3">
                  <RangeBar position={q?.fifty_two_week_position} />
                </td>
                <td className="py-2 text-right">
                  <button
                    type="button"
                    onClick={() => onRemove(t)}
                    aria-label={isId ? `Hapus ${t}` : `Remove ${t}`}
                    className="rounded p-1 text-[#52525b] hover:text-[#ff3b56]"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export function WatchlistPage({ layer }: { layer: Layer }) {
  const { watchlist, removeFromWatchlist, alerts, removeAlert, language } = useUIStore()
  const isId = language === 'id'
  const tickers = watchlist.filter((t) => tickerInLayer(t, layer))

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['quotes', 'batch', 'layer-watchlist', tickers.join(',')],
    queryFn: () => fetchBatchQuotes(tickers.slice(0, 60)),
    enabled: tickers.length > 0,
    staleTime: 30_000,
    refetchInterval: 60_000,
  })
  const quotes = new Map((data ?? []).map((q) => [q.ticker.toUpperCase(), q]))
  const layerAlerts = alerts.filter((a) => a.is_active && tickerInLayer(a.ticker, layer))

  const handleRemove = (t: string) => {
    removeFromWatchlist(t)
    toast.success(isId ? `${t} dihapus dari watchlist` : `${t} removed from watchlist`)
  }
  const handleDeleteAlert = async (id: string) => {
    // Alerts live on the server; one it did not delete is still being checked there, so it stays listed.
    try {
      await deleteAlert(id)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : isId ? 'Alert gagal dihapus' : 'Alert could not be deleted')
      return
    }
    removeAlert(id)
  }

  const groups: { key: string; title: string; tickers: string[] }[] =
    layer === 'global'
      ? [
          ...MARKETS.map((m: Market) => ({
            key: m,
            title: `${MARKET_META[m].name[language]} · ${MARKET_META[m].currency}`,
            tickers: tickers.filter((t) => getTickerMarket(t) === m),
          })),
          { key: 'other', title: isId ? 'Bursa lain' : 'Other listings', tickers: tickers.filter((t) => getTickerMarket(t) === null) },
        ].filter((g) => g.tickers.length > 0)
      : [{ key: layer, title: isId ? 'Saham dipantau' : 'Watched names', tickers }]

  return (
    <div className="space-y-5 pb-16">
      <LayerHeader
        layer={layer}
        title="Watchlist"
        right={<span className="text-xs text-[#71717a]">{isId ? `${tickers.length} saham` : `${tickers.length} names`}</span>}
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          {tickers.length === 0 ? (
            <Panel>
              <p className="py-8 text-center text-sm text-[#71717a]">
                {isId
                  ? 'Belum ada saham di watchlist untuk pasar ini. Cari saham (Ctrl K) lalu tambahkan dari halamannya.'
                  : 'No watched names in this market yet. Search (Ctrl K) and add one from its page.'}
              </p>
            </Panel>
          ) : (
            groups.map((g) => (
              <Panel key={g.key} title={g.title}>
                {isError ? (
                  <ErrorState onRetry={() => refetch()} />
                ) : isLoading ? (
                  <LoadingRows rows={Math.min(g.tickers.length, 6)} />
                ) : (
                  <WatchRows tickers={g.tickers} quotes={quotes} onRemove={handleRemove} />
                )}
              </Panel>
            ))
          )}
        </div>

        <Panel eyebrow={isId ? 'Dicek terus di server' : 'Checked continuously on the server'} title={isId ? 'Alert harga aktif' : 'Active price alerts'}>
          {layerAlerts.length === 0 ? (
            <p className="py-4 text-sm text-[#71717a]">
              {isId ? 'Belum ada alert. Buat dari halaman saham.' : 'No alerts yet. Create one from a stock page.'}
            </p>
          ) : (
            <ul className="divide-y divide-[#16161a] text-[13px]">
              {layerAlerts.map((a) => (
                <li key={a.id} className="flex items-center justify-between gap-2 py-2">
                  <span className="font-mono font-semibold text-[#f4f4f5]">{a.ticker.replace(/\.(JK|SI)$/, '')}</span>
                  <span className="flex-1 text-[#a1a1aa]">
                    {a.condition === 'ABOVE' ? '≥' : '≤'} {formatCurrency(a.target_price, getStockCurrency(a.ticker))}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleDeleteAlert(a.id)}
                    aria-label={isId ? 'Hapus alert' : 'Delete alert'}
                    className="rounded p-1 text-[#52525b] hover:text-[#ff3b56]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>

      {/* The heatmap is its own card and shows the frequency and view the API used. */}
      {tickers.length >= 2 && <DenoisedCorrelationHeatmap initialTickers={tickers.slice(0, 8)} market={layerToMarket(layer)} />}
    </div>
  )
}
