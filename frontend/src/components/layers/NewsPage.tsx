'use client'

import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ExternalLink, RefreshCw, AlertTriangle } from 'lucide-react'
import { useUIStore } from '@/stores/useUIStore'
import { fetchNewsFeed } from '@/lib/api'
import { cn } from '@/lib/utils'
import { layerApiParam, type Layer } from '@/lib/markets'
import { MarketBadge, layerEyebrow } from '@/components/layers/shared'

const LENSES = ['ALL', 'TECH', 'MACRO', 'MARKETS'] as const

export function NewsPage({ layer }: { layer: Layer }) {
  const [lens, setLens] = useState<(typeof LENSES)[number]>('ALL')
  const { language } = useUIStore()
  const isId = language === 'id'

  const { data, error, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['news-feed', layer, lens],
    queryFn: () => fetchNewsFeed(lens, layerApiParam(layer)),
    staleTime: 180_000,
  })

  return (
    <div className="space-y-4 font-mono text-[#f4f4f5] pb-16">
      <div className="border-b border-[#222226] pb-3">
        <div className="text-[10px] uppercase font-mono tracking-widest text-[#71717a]">
          {layerEyebrow(layer, language)} · RSS
        </div>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mt-1">
          <h1 className="text-xl font-bold tracking-tight text-[#f4f4f5]">
            {isId ? 'Berita Pasar Live' : 'Live Market News'}
          </h1>

          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1.5 overflow-x-auto scrollbar-none text-xs">
              {LENSES.map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setLens(tab)}
                  className={cn(
                    'px-2.5 py-1 rounded transition-colors whitespace-nowrap text-xs font-semibold cursor-pointer',
                    lens === tab
                      ? 'bg-[#f4f4f5] text-[#09090b] font-bold'
                      : 'bg-[#0f0f12] text-[#a1a1aa] border border-[#222226] hover:text-[#f4f4f5]'
                  )}
                >
                  {tab}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={() => refetch()}
              disabled={isFetching}
              title="Refresh headlines"
              className="p-1.5 rounded border border-[#222226] bg-[#0f0f12] text-[#a1a1aa] hover:text-[#f4f4f5] cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={cn('h-3.5 w-3.5', isFetching && 'animate-spin')} />
            </button>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between text-xs pb-1 border-b border-[#222226]">
        <span className="text-[#71717a] text-[10px] uppercase tracking-wider">
          LENS: {lens} · NEWEST FIRST
        </span>
        <span className="text-[#a1a1aa] text-[10px]">
          {data ? `${data.count} LIVE HEADLINES` : 'LOADING...'}
        </span>
      </div>

      {isError && (
        <div className="p-4 rounded border border-red-900/40 bg-[#0f0f12] text-xs text-red-400 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            {isId ? 'Belum terhubung' : 'Not connected'} · {error instanceof Error ? error.message : isId ? 'API tidak menjawab' : 'the API did not answer'}
          </span>
        </div>
      )}

      {data && data.unavailable_feeds.length > 0 && (
        <div className="text-[11px] text-[#a1a1aa]">
          {`${isId ? 'Belum terhubung' : 'Not connected'} · ${data.unavailable_feeds.map((f) => `${f.source} (${f.reason})`).join(', ')}`}
          {isId ? ' — berita dari feed ini tidak ada di daftar.' : ' — headlines from these feeds are missing.'}
        </div>
      )}

      {isLoading ? (
        <div className="py-16 text-center text-xs text-[#71717a]">{isId ? 'Memuat…' : 'Loading…'}</div>
      ) : data && data.articles.length === 0 ? (
        <div className="py-16 text-center text-xs text-[#71717a]">
          {isId ? 'Belum ada berita untuk topik ini.' : 'No headlines for this topic right now.'}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {(data?.articles ?? []).map((article, idx) => (
            <a
              key={`${article.link}-${idx}`}
              href={article.link}
              target="_blank"
              rel="noopener noreferrer"
              className="bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-2 hover:border-[#3f3f46] transition-colors flex flex-col justify-between group"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="flex min-w-0 items-center gap-1.5">
                    {layer === 'global' && article.market && <MarketBadge market={article.market} />}
                    <span className="text-[#a1a1aa] font-semibold truncate">{article.source}</span>
                  </span>
                  <span className="text-[#71717a] shrink-0">{article.published_display}</span>
                </div>
                <h2 className="text-sm font-bold text-[#f4f4f5] font-sans leading-snug group-hover:text-white flex items-start justify-between gap-2">
                  <span>{article.title}</span>
                  <ExternalLink className="h-3.5 w-3.5 text-[#71717a] group-hover:text-[#f4f4f5] shrink-0 mt-1" />
                </h2>
              </div>
              <div className="flex flex-wrap gap-1.5 pt-2 border-t border-[#222226]/70">
                {article.tags.map((tag) => (
                  <span
                    key={tag}
                    className="text-[9px] px-1.5 py-0.5 rounded bg-[#141418] border border-[#222226] text-[#a1a1aa]"
                  >
                    {tag}
                  </span>
                ))}
              </div>
            </a>
          ))}
        </div>
      )}
    </div>
  )
}
