'use client'

import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { SessionBar, SessionDot } from '@/components/features/SessionBar'
import { SessionRuler } from '@/components/features/SessionRuler'
import { Change, ErrorState, LayerHeader, LoadingRows, MarketBadge, Panel, StockTable } from '@/components/layers/shared'
import { useMovers, useScreener } from '@/hooks/useLayerData'
import { fetchBatchQuotes, fetchCalendarEvents } from '@/lib/api'
import { formatCurrency, formatEventTitle, formatIndexPoints } from '@/lib/formatters'
import {
  MARKETS,
  MARKET_META,
  getTickerMarket,
  layerApiParam,
  layerHref,
  layerToMarket,
  marketToLayer,
  tickerInLayer,
  type Layer,
  type Market,
} from '@/lib/markets'
import type { StockQuote } from '@/types/stock'
import { useMarketProfiles } from '@/hooks/useMarketProfiles'
import { useUIStore } from '@/stores/useUIStore'

/** S3: each market's benchmark index comes from the API's market profile, not a ticker typed in here. */
function useBenchmarks(markets: readonly Market[]) {
  const profiles = useMarketProfiles()
  return markets.map((m) => profiles?.find((p) => p.code === m)?.benchmark ?? null)
}

function useIndexQuotes(markets: readonly Market[]) {
  const tickers = useBenchmarks(markets).flatMap((b) => (b ? [b.ticker] : []))
  return useQuery({
    queryKey: ['layer-index-quotes', tickers.join(',')],
    queryFn: () => fetchBatchQuotes(tickers),
    staleTime: 60_000,
    refetchInterval: 60_000,
    enabled: tickers.length > 0,
  })
}

function IndexFigure({ quote, market }: { quote?: StockQuote; market: Market }) {
  const meta = MARKET_META[market]
  const [benchmark] = useBenchmarks([market])
  return (
    <div>
      <div className="text-xs text-[#71717a]">
        {benchmark?.name ?? '—'} · {meta.currency}
      </div>
      <div className="mt-1 flex items-baseline gap-3">
        <span className="text-2xl font-semibold tabular-nums text-[#f4f4f5]">
          {quote ? formatIndexPoints(quote.current_price) : '—'}
        </span>
        <Change value={quote?.change_percent} className="text-sm" />
      </div>
    </div>
  )
}

function UpcomingEvents({ layer }: { layer: Layer }) {
  const language = useUIStore((s) => s.language)
  const isId = language === 'id'
  const { data, isLoading } = useQuery({
    queryKey: ['calendar-events', layer],
    queryFn: () => fetchCalendarEvents(layerApiParam(layer)),
    staleTime: 600_000,
  })
  const events = (data?.events ?? []).filter((e) => e.days_away >= 0).slice(0, 6)
  return (
    <Panel
      eyebrow={isId ? 'Laba, dividen, makro & libur bursa' : 'Earnings, dividends, macro & holidays'}
      title={isId ? 'Akan datang' : 'Coming up'}
      right={
        <Link href={layerHref(layer, 'calendar')} className="text-xs text-[#a1a1aa] hover:text-[#f4f4f5] hover:underline">
          {isId ? 'Kalender lengkap' : 'Full calendar'}
        </Link>
      }
    >
      {isLoading ? (
        <LoadingRows rows={4} />
      ) : events.length === 0 ? (
        <p className="py-4 text-sm text-[#71717a]">{isId ? 'Belum ada event terjadwal.' : 'Nothing scheduled yet.'}</p>
      ) : (
        <ul className="divide-y divide-[#16161a] text-[13px]">
          {events.map((e) => (
            <li key={`${e.market}-${e.ticker}-${e.type}-${e.date_iso}`} className="flex items-baseline justify-between gap-3 py-2">
              <span className="w-24 shrink-0 font-mono text-xs text-[#a1a1aa]">{e.date_label}</span>
              <span className="flex-1 truncate text-[#e4e4e7]">{formatEventTitle(e)}</span>
              <span className="font-mono text-[10px] text-[#71717a]">{e.status}</span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  )
}

function GlobalOverview() {
  const language = useUIStore((s) => s.language)
  const watchlist = useUIStore((s) => s.watchlist)
  const isId = language === 'id'
  const indices = useIndexQuotes(MARKETS)
  const benchmarks = useBenchmarks(MARKETS)
  const movers = useMovers('global')
  const watched = watchlist.filter((t) => getTickerMarket(t) !== null).slice(0, 18)
  const watchQuotes = useQuery({
    queryKey: ['quotes', 'batch', 'overview-watchlist', watched.join(',')],
    queryFn: () => fetchBatchQuotes(watched),
    enabled: watched.length > 0,
    staleTime: 60_000,
  })
  const quoteBy = new Map((watchQuotes.data ?? []).map((q) => [q.ticker.toUpperCase(), q]))
  const now = new Date()

  return (
    <div className="space-y-5 pb-16">
      <LayerHeader
        layer="global"
        title={now.toLocaleDateString(isId ? 'id-ID' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long' })}
      />

      {/* P6: one SGT ruler for all three markets, lit while in session; no "Open"/"Closed" words */}
      <SessionRuler markets={MARKETS} />

      <div id="tour-market-summary" className="grid gap-3 md:grid-cols-3">
        {MARKETS.map((m, i) => {
          const quote = indices.data?.find((q) => q.ticker.toUpperCase() === benchmarks[i]?.ticker)
          return (
            <Link
              key={m}
              href={layerHref(marketToLayer(m))}
              className="space-y-4 rounded-lg border border-[#1f1f23] bg-[#0c0c0f] p-4 transition-colors hover:border-[#3f3f46]"
            >
              <span className="text-[15px] font-semibold text-[#f4f4f5]">{MARKET_META[m].name[language]}</span>
              <IndexFigure quote={quote} market={m} />
            </Link>
          )
        })}
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Panel
          className="lg:col-span-3"
          eyebrow={isId ? 'Gabungan US · SGX · IDX' : 'Across US · SGX · IDX'}
          title={isId ? 'Penggerak terbesar hari ini' : "Today's biggest moves"}
          right={
            <Link href={layerHref('global', 'movers')} className="text-xs text-[#a1a1aa] hover:text-[#f4f4f5] hover:underline">
              {isId ? 'Semua penggerak' : 'All movers'}
            </Link>
          }
        >
          {movers.isError ? (
            <ErrorState onRetry={() => movers.refetch()} />
          ) : movers.isLoading ? (
            <LoadingRows />
          ) : (
            <StockTable rows={[...(movers.data?.gainers ?? []).slice(0, 4), ...(movers.data?.losers ?? []).slice(0, 4)]} showMarket />
          )}
        </Panel>

        <Panel
          className="lg:col-span-2"
          eyebrow={isId ? 'Tiap pasar dalam mata uangnya sendiri' : 'Each market in its own currency'}
          title="Watchlist"
          right={
            <Link href={layerHref('global', 'watchlist')} className="text-xs text-[#a1a1aa] hover:text-[#f4f4f5] hover:underline">
              {isId ? 'Buka' : 'Open'}
            </Link>
          }
        >
          {watched.length === 0 ? (
            <p className="py-4 text-sm text-[#71717a]">{isId ? 'Watchlist masih kosong.' : 'Your watchlist is empty.'}</p>
          ) : (
            <div className="space-y-3 text-[13px]">
              {MARKETS.map((m) => {
                const tickers = watched.filter((t) => getTickerMarket(t) === m)
                if (tickers.length === 0) return null
                return (
                  <div key={m}>
                    <div className="mb-1 flex justify-between text-xs text-[#71717a]">
                      <span>{MARKET_META[m].name[language]}</span>
                      <span>{MARKET_META[m].currency}</span>
                    </div>
                    <ul className="divide-y divide-[#16161a]">
                      {tickers.map((t) => {
                        const q = quoteBy.get(t.toUpperCase())
                        return (
                          <li key={t} className="flex items-center justify-between gap-2 py-1.5">
                            <Link href={`/stocks/${encodeURIComponent(t)}`} className="w-16 font-mono font-semibold text-[#f4f4f5] hover:underline">
                              {t.replace(/\.(JK|SI)$/, '')}
                            </Link>
                            <span className="flex-1 truncate text-[#a1a1aa]">{q?.company_name ?? ''}</span>
                            <span className="font-mono tabular-nums text-[#e4e4e7]">
                              {q ? formatCurrency(q.current_price, MARKET_META[m].currency) : '—'}
                            </span>
                            <Change value={q?.change_percent} className="w-16 text-right" />
                          </li>
                        )
                      })}
                    </ul>
                  </div>
                )
              })}
            </div>
          )}
        </Panel>
      </div>
    </div>
  )
}

function MarketOverview({ layer, market }: { layer: Layer; market: Market }) {
  const language = useUIStore((s) => s.language)
  const watchlist = useUIStore((s) => s.watchlist)
  const isId = language === 'id'
  const meta = MARKET_META[market]
  const indices = useIndexQuotes([market])
  const universe = useScreener(layer)
  const movers = useMovers(layer)
  const rows = [...(universe.data?.rows ?? [])].sort((a, b) => (b.market_cap ?? 0) - (a.market_cap ?? 0))
  const watchedHere = watchlist.filter((t) => tickerInLayer(t, layer)).length

  return (
    <div className="space-y-5 pb-16">
      <LayerHeader
        layer={layer}
        title={meta.name[language]}
        right={<SessionDot market={market} />}
      >
        <SessionBar market={market} />
      </LayerHeader>

      <div id="tour-market-summary" className="grid gap-3 sm:grid-cols-3">
        <Panel className="sm:col-span-1">
          <IndexFigure quote={indices.data?.[0]} market={market} />
        </Panel>
        <Panel className="sm:col-span-2">
          <div className="grid grid-cols-2 gap-4 text-[13px]">
            <div>
              <div className="text-xs text-[#71717a]">{isId ? 'Naik terbesar' : 'Top gainer'}</div>
              {movers.data?.gainers[0] ? (
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="font-mono font-semibold text-[#f4f4f5]">{movers.data.gainers[0].ticker.replace(/\.(JK|SI)$/, '')}</span>
                  <Change value={movers.data.gainers[0].change_percent} />
                </div>
              ) : (
                <div className="mt-1 text-[#52525b]">—</div>
              )}
            </div>
            <div>
              <div className="text-xs text-[#71717a]">{isId ? 'Turun terbesar' : 'Top loser'}</div>
              {movers.data?.losers[0] ? (
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="font-mono font-semibold text-[#f4f4f5]">{movers.data.losers[0].ticker.replace(/\.(JK|SI)$/, '')}</span>
                  <Change value={movers.data.losers[0].change_percent} />
                </div>
              ) : (
                <div className="mt-1 text-[#52525b]">—</div>
              )}
            </div>
            <div className="col-span-2 flex items-center gap-2 text-xs text-[#71717a]">
              <MarketBadge market={market} />
              {isId
                ? `${watchedHere} saham ${market} di watchlist Anda · ${meta.exchange} · jam ${meta.tzLabel}`
                : `${watchedHere} ${market} names in your watchlist · ${meta.exchange} · ${meta.tzLabel} hours`}
            </div>
          </div>
        </Panel>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel
          className="lg:col-span-2"
          eyebrow={isId ? 'Saham dipantau · urut kapitalisasi' : 'Tracked names · by market cap'}
          title={isId ? 'Saham' : 'Stocks'}
        >
          <div id="tour-stock-grid">
            {universe.isError ? (
              <ErrorState onRetry={() => universe.refetch()} />
            ) : universe.isLoading ? (
              <LoadingRows rows={10} />
            ) : (
              <StockTable rows={rows} />
            )}
          </div>
        </Panel>
        <UpcomingEvents layer={layer} />
      </div>
    </div>
  )
}

export function OverviewPage({ layer }: { layer: Layer }) {
  const market = layerToMarket(layer)
  return market ? <MarketOverview layer={layer} market={market} /> : <GlobalOverview />
}
