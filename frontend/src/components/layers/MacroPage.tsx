'use client'

import { useQuery } from '@tanstack/react-query'
import { RefreshCw } from 'lucide-react'
import { Change, ErrorState, LayerHeader, LoadingRows, MarketBadge, NotConnected, Panel } from '@/components/layers/shared'
import { fetchMacroIntelligence } from '@/lib/api'
import { layerApiParam, type Layer, type Market } from '@/lib/markets'
import { cn } from '@/lib/utils'
import { useUIStore } from '@/stores/useUIStore'
import { formatNumber } from '@/lib/formatters'
import type { CommodityRow } from '@/types/stock'

const WHY_IT_MATTERS: Record<Market, { en: string; id: string }> = {
  US: {
    en: 'Sets the price of dollar funding. A shift in the Fed range moves every USD-priced asset, Asian stocks included.',
    id: 'Menentukan harga dana dolar. Perubahan suku bunga Fed menggerakkan semua aset berdenominasi USD, termasuk saham Asia.',
  },
  SGX: {
    en: 'MAS steers policy through the SGD exchange rate, not a rate. SORA is what SGD loans and REIT debt are priced off.',
    id: 'MAS mengatur kebijakan lewat kurs SGD, bukan suku bunga. SORA menjadi acuan harga pinjaman SGD dan utang REIT.',
  },
  IDX: {
    en: 'Drives rupiah deposit and loan rates. BI often moves to defend the rupiah, which hits banks and importers first.',
    id: 'Menggerakkan bunga deposito dan kredit rupiah. BI kerap bergerak untuk menjaga rupiah, yang paling terasa di bank dan importir.',
  },
}

/** "09 Dec 12:59 SGT" for an ISO time from the API. */
function sgtTime(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${d.toLocaleString('en-GB', { timeZone: 'Asia/Singapore', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false })} SGT`
}

/** Futures from the API's macro feed; a contract it could not price shows as not connected, never a placeholder. */
function Commodities({ rows }: { rows: CommodityRow[] }) {
  const language = useUIStore((s) => s.language)
  const isId = language === 'id'
  return (
    <Panel eyebrow={isId ? 'Kontrak berjangka, harga terakhir' : 'Futures, last price'} title={isId ? 'Komoditas' : 'Commodities'}>
      <ul className="grid gap-x-6 divide-y divide-[#16161a] text-[13px] sm:grid-cols-2 sm:divide-y-0">
        {rows.map((c) => (
          <li key={c.ticker} className="flex items-baseline justify-between gap-3 py-2" title={[c.source, sgtTime(c.as_of)].filter(Boolean).join(' · ')}>
            <span className="flex-1 truncate text-[#e4e4e7]">{isId ? c.name_id : c.name}</span>
            {c.status === 'ok' && c.price !== null ? (
              <>
                <span className="font-mono tabular-nums text-[#e4e4e7]">
                  {formatNumber(c.price, 2)} <span className="text-[#52525b]">{c.unit}</span>
                </span>
                <Change value={c.change_percent} className="w-16 text-right" />
              </>
            ) : (
              <NotConnected note={c.reason ?? undefined} />
            )}
          </li>
        ))}
      </ul>
    </Panel>
  )
}

export function MacroPage({ layer }: { layer: Layer }) {
  const language = useUIStore((s) => s.language)
  const isId = language === 'id'

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['macro-intelligence', layer],
    queryFn: () => fetchMacroIntelligence(layerApiParam(layer)),
    staleTime: 300_000,
  })
  const banks = data?.central_banks ?? []
  const wantsTreasury = layer === 'global' || layer === 'us'

  return (
    <div className="space-y-5 pb-16">
      <LayerHeader
        layer={layer}
        title={isId ? 'Suku bunga dan makro' : 'Rates and macro'}
        right={
          <button
            type="button"
            onClick={() => refetch()}
            disabled={isFetching}
            className="flex items-center gap-1.5 rounded-md border border-[#222226] px-2.5 py-1 text-[13px] text-[#a1a1aa] hover:text-[#f4f4f5] disabled:opacity-50"
          >
            <RefreshCw className={cn('h-3.5 w-3.5', isFetching && 'animate-spin')} />
            {isId ? 'Muat ulang' : 'Refresh'}
          </button>
        }
      />

      {isError ? (
        <ErrorState onRetry={() => refetch()} />
      ) : (
        <>
          <Panel eyebrow={isId ? 'Kebijakan moneter' : 'Monetary policy'} title={isId ? 'Bank sentral' : 'Central banks'}>
            {isLoading ? (
              <LoadingRows rows={3} />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-[13px]">
                  <thead>
                    <tr className="border-b border-[#1f1f23] text-left text-xs text-[#71717a]">
                      <th className="py-2 pr-3 font-normal">{isId ? 'Bank' : 'Bank'}</th>
                      <th className="py-2 pr-3 font-normal">{isId ? 'Indikator' : 'Indicator'}</th>
                      <th className="py-2 pr-3 text-right font-normal">{isId ? 'Level' : 'Setting'}</th>
                      <th className="py-2 font-normal">{isId ? 'Kenapa penting' : 'Why it matters'}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {banks.map((b) => (
                      <tr key={b.market} className="border-b border-[#16161a] align-top last:border-0">
                        <td className="py-2.5 pr-3">
                          <span className="flex items-center gap-2 text-[#e4e4e7]">
                            <MarketBadge market={b.market} />
                            {b.bank}
                          </span>
                        </td>
                        <td className="py-2.5 pr-3 text-[#a1a1aa]">{b.indicator}</td>
                        <td className="py-2.5 pr-3 text-right font-mono tabular-nums">
                          {b.status !== 'not_connected' && b.value_pct !== null ? (
                            <span className="text-[#f4f4f5]" title={[b.source, b.as_of].filter(Boolean).join(' · ')}>
                              {b.value_pct.toFixed(2)}%
                              {b.status === 'manual' && (
                                <span className="block text-[10px] text-[#71717a]">
                                  {isId ? 'input manual' : 'entered by hand'} · {b.as_of}
                                </span>
                              )}
                            </span>
                          ) : (
                            <NotConnected note={b.reason ?? undefined} />
                          )}
                        </td>
                        <td className="max-w-[420px] py-2.5 text-[#a1a1aa]">{WHY_IT_MATTERS[b.market][language]}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>

          {data?.fx && data.fx.length > 0 && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {data.fx.map((item) => (
                <div key={item.pair} className="rounded-lg border border-[#1f1f23] bg-[#0c0c0f] p-3">
                  <div className="font-mono text-xs text-[#71717a]">{item.pair}</div>
                  {item.status === 'ok' && item.rate !== null ? (
                    <>
                      <div className="mt-1 text-lg font-semibold tabular-nums text-[#f4f4f5]">
                        {formatNumber(item.rate, item.rate > 100 ? 2 : 4)}
                      </div>
                      <Change value={item.change_percent} className="text-xs" />
                      <div className="mt-1 text-[10px] text-[#52525b]">
                        {item.source} · {sgtTime(item.as_of)}
                      </div>
                    </>
                  ) : (
                    <div className="mt-2">
                      <NotConnected note={item.reason ?? undefined} />
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            {wantsTreasury && !isLoading && !(data?.treasury && data.treasury.curve.length > 0) && (
              <Panel eyebrow="US Treasury" title={isId ? 'Kurva imbal hasil AS' : 'US yield curve'}>
                <NotConnected note={isId ? 'kurva US Treasury gagal diambil' : 'the US Treasury curve could not be fetched'} />
              </Panel>
            )}
            {data?.treasury && data.treasury.curve.length > 0 && (
              <Panel
                eyebrow={data.treasury.source}
                title={isId ? 'Kurva imbal hasil AS (vs 1 bulan lalu)' : 'US yield curve (vs 1 month ago)'}
                right={data.treasury.as_of_date ? <span className="text-xs text-[#71717a]">{data.treasury.as_of_date}</span> : undefined}
              >
                <div className="grid grid-cols-4 gap-2 sm:grid-cols-8">
                  {data.treasury.curve.map((pt) => (
                    <div key={pt.tenor} className="rounded border border-[#1f1f23] p-2 text-center">
                      <div className="text-[10px] text-[#71717a]">{pt.tenor}</div>
                      <div className="mt-1 font-mono text-xs font-semibold tabular-nums text-[#f4f4f5]">
                        {pt.yield_pct !== null ? `${pt.yield_pct.toFixed(2)}%` : '—'}
                      </div>
                      {pt.change_1m_bps !== null && (
                        <div className="mt-0.5 font-mono text-[9px] tabular-nums text-[#71717a]">
                          {pt.change_1m_bps >= 0 ? '+' : ''}
                          {pt.change_1m_bps} bps
                        </div>
                      )}
                    </div>
                  ))}
                </div>
                <div className="mt-3 flex justify-between border-t border-[#16161a] pt-2 text-[13px]">
                  <span className="text-[#a1a1aa]">10Y − 2Y</span>
                  <span className="font-mono tabular-nums text-[#e4e4e7]">
                    {data.treasury.spread_10y_2y !== null
                      ? `${data.treasury.spread_10y_2y >= 0 ? '+' : ''}${data.treasury.spread_10y_2y.toFixed(2)}%`
                      : '—'}
                  </span>
                </div>
              </Panel>
            )}

            <Panel eyebrow="World Bank" title={isId ? 'Inflasi tahunan (CPI)' : 'Annual inflation (CPI)'}>
              {isLoading ? (
                <LoadingRows rows={3} />
              ) : !data || data.inflation.length === 0 ? (
                <NotConnected note={isId ? 'World Bank tidak mengirim angka CPI' : 'the World Bank sent no CPI figures'} />
              ) : (
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  {data.inflation.map((item) => (
                    <div key={item.country}>
                      <div className="text-xs text-[#71717a]">{item.label}</div>
                      <div className="mt-1 text-2xl font-semibold tabular-nums text-[#f4f4f5]">{item.cpi_pct.toFixed(2)}%</div>
                      <div className="text-[11px] text-[#52525b]">{item.period}</div>
                    </div>
                  ))}
                </div>
              )}
              {data?.mas && (
                <div className="mt-3 flex justify-between border-t border-[#16161a] pt-2 text-[13px]">
                  <span className="text-[#a1a1aa]">SORA ({data.mas.source})</span>
                  <span className="font-mono tabular-nums text-[#e4e4e7]">
                    {data.mas.sora_pct !== null ? `${data.mas.sora_pct.toFixed(3)}% · ${data.mas.as_of}` : <NotConnected note={data.mas.reason ?? undefined} />}
                  </span>
                </div>
              )}
            </Panel>
          </div>

          {data && data.commodities.length > 0 && <Commodities rows={data.commodities} />}
        </>
      )}
    </div>
  )
}
