'use client'

import type { ReactNode } from 'react'
import { useStockFilings, useStockNews, useStockResults } from '@/hooks/useCompanyData'
import { formatCurrency, formatDay, formatStatementAmount } from '@/lib/formatters'

/**
 * P1: the stock page's company blocks, each wired to its own API source (D1). A block whose source has nothing
 * for this stock says "Not connected" with the API's reason; it never shows another company's data.
 */

function Card({ kicker, title, className = '', children }: { kicker: string; title: string; className?: string; children: ReactNode }) {
  return (
    <div className={`bg-[#0f0f12] border border-[#222226] rounded-md p-3.5 space-y-2 text-xs ${className}`}>
      <div className="pb-1.5 border-b border-[#222226]">
        <div className="text-[10px] uppercase text-[#71717a]">{kicker}</div>
        <h3 className="font-bold text-[#f4f4f5]">{title}</h3>
      </div>
      {children}
    </div>
  )
}

function NotConnected({ reason, isId }: { reason?: string | null; isId: boolean }) {
  return (
    <p className="text-[#a1a1aa] leading-relaxed">
      <span className="text-[#f4f4f5] font-semibold">{isId ? 'Belum terhubung' : 'Not connected'}</span>
      {reason ? ` · ${reason}` : ''}
    </p>
  )
}

function Pending({ failed, isId }: { failed: boolean; isId: boolean }) {
  if (failed) return <NotConnected reason={isId ? 'API tidak menjawab' : 'The API did not answer'} isId={isId} />
  return <p className="text-[#71717a]">{isId ? 'Memuat…' : 'Loading…'}</p>
}

function Source({ source, extra }: { source: string; extra?: string }) {
  return (
    <div className="text-[10px] text-[#71717a] pt-1">
      Source: {source}
      {extra ? ` · ${extra}` : ''}
    </div>
  )
}

/** Summary card: the next earnings date from the results source, labelled as Yahoo's estimate. */
export function NextEarningsCard({ ticker, isId }: { ticker: string; isId: boolean }) {
  const { data, isError } = useStockResults(ticker)
  const next = data?.status === 'ok' ? data.next_earnings : null
  return (
    <div className="bg-[#0f0f12] border border-[#222226] rounded-md p-3">
      <div className="text-[#71717a] text-[10px] font-semibold mb-1">{isId ? 'LABA BERIKUTNYA' : 'NEXT EARNINGS'}</div>
      <div className={`text-2xl font-bold ${next ? 'text-[#f4f4f5]' : 'text-[#52525b]'}`}>{next ? formatDay(next) : '—'}</div>
      <div className="text-[10px] text-[#71717a] mt-1">
        {!data
          ? isError
            ? isId ? 'Belum terhubung · API tidak menjawab' : 'Not connected · the API did not answer'
            : isId ? 'Memuat…' : 'Loading…'
          : data.status !== 'ok'
            ? `${isId ? 'Belum terhubung' : 'Not connected'}${data.reason ? ` · ${data.reason}` : ''}`
            : next
              ? isId ? `Perkiraan ${data.source}` : `${data.source} estimate`
              : isId ? `Tidak ada tanggal mendatang dari ${data.source}` : `No upcoming date from ${data.source}`}
      </div>
    </div>
  )
}

function ResultsCard({ ticker, isId }: { ticker: string; isId: boolean }) {
  const { data, isError } = useStockResults(ticker)
  // The source may send no EPS at all (yfinance 1.7 has no Diluted EPS row): then the column is left out.
  const hasEps = data?.items.some((q) => q.eps_diluted !== null && q.eps_diluted !== undefined) ?? false
  return (
    <Card kicker={isId ? 'HASIL KUARTALAN' : 'QUARTERLY RESULTS'} title={isId ? 'Empat kuartal terakhir' : 'Last four quarters'} className="lg:col-span-2">
      {!data ? (
        <Pending failed={isError} isId={isId} />
      ) : data.status !== 'ok' || data.items.length === 0 ? (
        <NotConnected reason={data.reason} isId={isId} />
      ) : (
        <>
          <table className="w-full tabular-nums">
            <thead>
              <tr className="text-[10px] uppercase text-[#71717a] text-left">
                <th className="py-1 font-normal">{isId ? 'Akhir kuartal' : 'Quarter end'}</th>
                <th className="py-1 font-normal text-right">{isId ? 'Pendapatan' : 'Revenue'}</th>
                <th className="py-1 font-normal text-right">{isId ? 'Laba bersih' : 'Net income'}</th>
                {hasEps && <th className="py-1 font-normal text-right">{isId ? 'EPS dilusian' : 'Diluted EPS'}</th>}
              </tr>
            </thead>
            <tbody>
              {data.items.map((q) => (
                <tr key={q.period_end} className="border-t border-[#222226]/70">
                  <td className="py-1 text-[#a1a1aa]">{formatDay(q.period_end)}</td>
                  <td className="py-1 text-right text-[#f4f4f5]">{formatStatementAmount(q.revenue, data.currency)}</td>
                  <td className="py-1 text-right text-[#f4f4f5]">{formatStatementAmount(q.net_income, data.currency)}</td>
                  {hasEps && (
                    <td className="py-1 text-right text-[#f4f4f5]">
                      {q.eps_diluted === null || q.eps_diluted === undefined ? '—' : formatCurrency(q.eps_diluted, data.currency ?? null)}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          <Source
            source={data.source}
            extra={data.currency
              ? isId ? `dilaporkan dalam ${data.currency}` : `reported in ${data.currency}`
              : isId ? 'mata uang laporan tidak disebut' : 'reporting currency not given'}
          />
        </>
      )}
    </Card>
  )
}

function DividendGuidanceCard({ ticker, isId }: { ticker: string; isId: boolean }) {
  const { data, isError } = useStockResults(ticker)
  return (
    <Card kicker={isId ? 'DIVIDEN & PANDUAN' : 'DIVIDEND & GUIDANCE'} title={isId ? 'Tanggal dan panduan' : 'Dates and guidance'}>
      <div className="flex justify-between py-1 border-b border-[#222226]/70 gap-3">
        <span className="text-[#a1a1aa]">{isId ? 'Ex-dividen berikutnya' : 'Next ex-dividend'}</span>
        <span className="text-right text-[#f4f4f5]">
          {!data
            ? isError ? (isId ? 'Belum terhubung' : 'Not connected') : '…'
            : data.status !== 'ok'
              ? isId ? 'Belum terhubung' : 'Not connected'
              : data.next_ex_dividend
                ? `${formatDay(data.next_ex_dividend)} (${isId ? 'perkiraan' : 'est.'})`
                : isId ? 'Tidak ada tanggal mendatang' : 'No upcoming date'}
        </span>
      </div>
      <div className="py-1">
        <div className="text-[#a1a1aa] mb-0.5">{isId ? 'Panduan pendapatan' : 'Revenue guidance'}</div>
        <NotConnected reason={isId ? 'belum ada sumber panduan yang dipilih' : 'no guidance source has been chosen'} isId={isId} />
      </div>
      {data?.status === 'ok' && <Source source={data.source} />}
    </Card>
  )
}

function NewsCard({ ticker, isId }: { ticker: string; isId: boolean }) {
  const { data, isError } = useStockNews(ticker)
  return (
    <Card kicker={isId ? 'BERITA' : 'NEWS'} title={isId ? 'Berita saham ini' : 'Headlines for this stock'} className="lg:col-span-2">
      {!data ? (
        <Pending failed={isError} isId={isId} />
      ) : data.status !== 'ok' || data.items.length === 0 ? (
        <NotConnected reason={data.reason} isId={isId} />
      ) : (
        <>
          <ul className="space-y-1.5">
            {data.items.slice(0, 6).map((n) => (
              <li key={n.link} className="flex justify-between gap-3">
                <a href={n.link} target="_blank" rel="noopener noreferrer" className="text-[#f4f4f5] hover:underline font-sans">
                  {n.title}
                </a>
                <span className="shrink-0 text-[10px] text-[#71717a]">{n.published_display || n.source}</span>
              </li>
            ))}
          </ul>
          <Source source={data.source} />
        </>
      )}
    </Card>
  )
}

function FilingsCard({ ticker, isId }: { ticker: string; isId: boolean }) {
  const { data, isError } = useStockFilings(ticker)
  return (
    <Card kicker={isId ? 'FILING' : 'FILINGS'} title={isId ? 'Laporan ke regulator' : 'Regulatory filings'}>
      {!data ? (
        <Pending failed={isError} isId={isId} />
      ) : data.status !== 'ok' || data.items.length === 0 ? (
        <NotConnected reason={data.reason} isId={isId} />
      ) : (
        <>
          <ul className="space-y-1">
            {data.items.slice(0, 6).map((f) => (
              <li key={f.url} className="flex justify-between gap-3">
                <a href={f.url} target="_blank" rel="noopener noreferrer" className="text-[#f4f4f5] hover:underline">
                  {f.form}
                </a>
                <span className="text-[#71717a]">{formatDay(f.filed)}</span>
              </li>
            ))}
          </ul>
          <Source source={data.source} />
        </>
      )}
    </Card>
  )
}

/** Results and dividend/guidance on one row, news and filings on the next. */
export function CompanyDataBlocks({ ticker, isId }: { ticker: string; isId: boolean }) {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 font-mono">
      <ResultsCard ticker={ticker} isId={isId} />
      <DividendGuidanceCard ticker={ticker} isId={isId} />
      <NewsCard ticker={ticker} isId={isId} />
      <FilingsCard ticker={ticker} isId={isId} />
    </div>
  )
}
