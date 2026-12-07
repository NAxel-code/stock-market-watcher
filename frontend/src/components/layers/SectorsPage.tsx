'use client'

import { Change, ErrorState, LayerHeader, LoadingRows, Panel } from '@/components/layers/shared'
import { useSectors } from '@/hooks/useLayerData'
import { MARKETS, type Layer } from '@/lib/markets'
import { useUIStore } from '@/stores/useUIStore'

export function SectorsPage({ layer }: { layer: Layer }) {
  const language = useUIStore((s) => s.language)
  const isId = language === 'id'
  const { data, isLoading, isError, refetch } = useSectors(layer)
  const isGlobal = layer === 'global'
  const sectors = data?.sectors ?? []
  const maxAbs = Math.max(0.5, ...sectors.map((s) => Math.abs(s.avg_change_percent ?? 0)))

  return (
    <div className="space-y-5 pb-16">
      <LayerHeader layer={layer} title={isId ? 'Sektor' : 'Sectors'} />
      <Panel
        eyebrow={isId ? 'Perubahan harian per sektor, bobot kapitalisasi pasar' : 'Daily change per sector, weighted by market cap'}
        title={isId ? 'Kinerja sektor hari ini' : 'Sector performance today'}
      >
        {isError ? (
          <ErrorState onRetry={() => refetch()} />
        ) : isLoading ? (
          <LoadingRows rows={8} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-[13px]">
              <thead>
                <tr className="border-b border-[#1f1f23] text-left text-xs text-[#71717a]">
                  <th className="py-2 pr-3 font-normal">{isId ? 'Sektor' : 'Sector'}</th>
                  <th className="py-2 pr-3 font-normal">1D</th>
                  {isGlobal && MARKETS.map((m) => <th key={m} className="py-2 pr-3 text-right font-normal">{m}</th>)}
                  <th className="py-2 pr-3 text-right font-normal">{isId ? 'Saham' : 'Names'}</th>
                  <th className="py-2 pr-3 font-normal">{isId ? 'Terbaik' : 'Best'}</th>
                  <th className="py-2 font-normal">{isId ? 'Terlemah' : 'Worst'}</th>
                </tr>
              </thead>
              <tbody>
                {sectors.map((s) => {
                  const change = s.avg_change_percent ?? 0
                  const width = (Math.abs(change) / maxAbs) * 50
                  return (
                    <tr key={s.sector} className="border-b border-[#16161a] last:border-0">
                      <td className="py-2 pr-3 text-[#e4e4e7]">{s.sector}</td>
                      <td className="py-2 pr-3">
                        <span className="flex items-center gap-2">
                          <span className="relative h-1.5 w-28 rounded-full bg-[#18181b]">
                            <span className="absolute inset-y-0 left-1/2 w-px bg-[#3f3f46]" />
                            <span
                              className={change >= 0 ? 'absolute inset-y-0 rounded-full bg-[#00e599]' : 'absolute inset-y-0 rounded-full bg-[#ff3b56]'}
                              style={
                                change >= 0
                                  ? { left: '50%', width: `${width}%` }
                                  : { right: '50%', width: `${width}%` }
                              }
                            />
                          </span>
                          <Change value={s.avg_change_percent} />
                        </span>
                      </td>
                      {isGlobal &&
                        MARKETS.map((m) => (
                          <td key={m} className="py-2 pr-3 text-right">
                            <Change value={s.by_market[m]} />
                          </td>
                        ))}
                      <td className="py-2 pr-3 text-right font-mono tabular-nums text-[#a1a1aa]">{s.count}</td>
                      <td className="py-2 pr-3 font-mono text-xs text-[#a1a1aa]">{s.best}</td>
                      <td className="py-2 font-mono text-xs text-[#a1a1aa]">{s.worst}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  )
}
