'use client'

import { useState, useEffect, useCallback, useMemo, useRef } from 'react'
import Link from 'next/link'
import {
  Briefcase,
  AlertTriangle,
  PieChart,
  Plus,
  RefreshCw,
  Trash2,
  RotateCcw,
  Layers,
  Globe2,
  Coins,
  Cloud,
} from 'lucide-react'
import { useUIStore } from '@/stores/useUIStore'
import {
  analyzeCustomPortfolio,
  deletePersistedHolding,
  ensureClientWorkspaceId,
  fetchDefaultPortfolio,
  fetchPersistedHoldings,
  resetPersistedHoldings,
  upsertPersistedHolding,
} from '@/lib/api'
import { cn } from '@/lib/utils'
import { formatCurrency, formatNumber, formatPercent } from '@/lib/formatters'
import type {
  PortfolioHoldingItem,
  PortfolioAnalysisResponse,
  SleeveKey,
} from '@/types/stock'
import { MARKET_META, layerHref, layerToMarket, tickerInLayer, type Layer } from '@/lib/markets'
import { layerEyebrow, NotConnected } from '@/components/layers/shared'
import { isSampleHoldings } from '@/lib/portfolio-sample'
import { PerformancePanel, SleevesPanel } from '@/components/layers/PortfolioModel'

type AllocationTab = 'SECTOR' | 'COUNTRY' | 'CURRENCY'

const STORAGE_KEY = 'stockpulse_portfolio_holdings'

let fallbackSeq = 0
function createHoldingId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `pos-${crypto.randomUUID().slice(0, 8)}`
  }
  fallbackSeq += 1
  return `pos-${fallbackSeq}`
}

export function PortfolioPage({ layer }: { layer: Layer }) {
  const { language, displayCurrency, user } = useUIStore()
  const market = layerToMarket(layer)
  // A market layer reports in its own currency; Global uses the totals currency from the account menu.
  const baseCurrency = market ? MARKET_META[market].currency : displayCurrency === 'NATIVE' ? 'USD' : displayCurrency

  const [holdings, setHoldings] = useState<PortfolioHoldingItem[]>([])
  const [layerAnalysis, setAnalysis] = useState<PortfolioAnalysisResponse | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isCloudSynced, setIsCloudSynced] = useState(false)
  const [sampleHoldings, setSampleHoldings] = useState<PortfolioHoldingItem[] | null>(null)
  const [allocationTab, setAllocationTab] = useState<AllocationTab>('SECTOR')
  const [isAddModalOpen, setIsAddModalOpen] = useState(false)

  // New position form state
  const [newTicker, setNewTicker] = useState('')
  const [newName, setNewName] = useState('')
  const [newExchange, setNewExchange] = useState<string>(market ?? 'US')
  const [newShares, setNewShares] = useState('')
  const [newCostBasis, setNewCostBasis] = useState('')
  const [newCurrency, setNewCurrency] = useState<string>(market ? MARKET_META[market].currency : 'USD')
  const [newSector] = useState('Technology')
  const [newCountry, setNewCountry] = useState<string>(market === 'IDX' ? 'ID' : market === 'SGX' ? 'SG' : 'US')
  const [newSleeve, setNewSleeve] = useState<SleeveKey | ''>('')

  // B6: the whole portfolio is analysed; a market layer only gets its own holdings back (Global keeps all).
  // Only the newest request may set the analysis: an older, slower answer (say, the initial load's,
  // landing after a position was added) would otherwise put the old holdings back on screen.
  const latestRequest = useRef(0)
  const runAnalysis = useCallback(async (items: PortfolioHoldingItem[], curr: string) => {
    if (!items.some((h) => tickerInLayer(h.ticker, layer))) return
    const request = ++latestRequest.current
    try {
      const resp = await analyzeCustomPortfolio(items, curr, layerToMarket(layer))
      if (request === latestRequest.current) setAnalysis(resp)
    } catch (err) {
      console.error('Failed to analyze portfolio:', err)
    }
  }, [layer])
  const visibleCount = useMemo(() => holdings.filter((h) => tickerInLayer(h.ticker, layer)).length, [holdings, layer])
  const analysis = visibleCount > 0 ? layerAnalysis : null

  // P5: the public sample, to tell an untouched copy of it from the visitor's own holdings
  useEffect(() => {
    let active = true
    fetchDefaultPortfolio()
      .then((sample) => {
        if (active) setSampleHoldings(sample)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [])
  const isSample = sampleHoldings !== null && isSampleHoldings(holdings, sampleHoldings)

  // The load below runs once per user; it reads the currency at the time its answer arrives, not at mount.
  const baseCurrencyRef = useRef(baseCurrency)
  useEffect(() => {
    baseCurrencyRef.current = baseCurrency
  }, [baseCurrency])

  // 1. Initial Load & Cloud Sync
  useEffect(() => {
    let active = true
    async function loadInitial() {
      ensureClientWorkspaceId()
      setIsLoading(true)
      try {
        let initialHoldings: PortfolioHoldingItem[]
        try {
          initialHoldings = await fetchPersistedHoldings()
          if (active) setIsCloudSynced(true)
          localStorage.setItem(STORAGE_KEY, JSON.stringify(initialHoldings))
        } catch {
          const saved = localStorage.getItem(STORAGE_KEY)
          if (saved) {
            initialHoldings = JSON.parse(saved)
          } else {
            initialHoldings = await fetchDefaultPortfolio()
            localStorage.setItem(STORAGE_KEY, JSON.stringify(initialHoldings))
          }
          if (active) setIsCloudSynced(false)
        }
        if (!active) return
        setHoldings(initialHoldings)
        await runAnalysis(initialHoldings, baseCurrencyRef.current)
      } catch (err) {
        console.error('Failed to load portfolio:', err)
      } finally {
        if (active) setIsLoading(false)
      }
    }
    void loadInitial()
    return () => {
      active = false
    }
  }, [user?.id]) // Reload from cloud when user signs in/out

  // 2. Re-analyze when Base Currency changes. Holding edits (load, add, delete, reset) already call
  // runAnalysis with the new list, so `holdings` is read here but is not a trigger: listing it sent
  // every edit to the API twice, and whichever answer came back last won.
  useEffect(() => {
    if (!holdings.some((h) => tickerInLayer(h.ticker, layer))) return
    const request = ++latestRequest.current
    analyzeCustomPortfolio(holdings, baseCurrency, layerToMarket(layer))
      .then((resp) => {
        if (request === latestRequest.current) setAnalysis(resp)
      })
      .catch((err) => {
        console.error('Failed to analyze portfolio:', err)
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps -- holdings is read, not a trigger (see above)
  }, [baseCurrency, layer])

  // 3. Actions: Add Position
  const handleAddPosition = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newTicker || !newShares || !newCostBasis) return

    const uniqueId = createHoldingId()

    const newHolding: PortfolioHoldingItem = {
      id: uniqueId,
      ticker: newTicker.trim().toUpperCase(),
      company_name: newName.trim() || newTicker.trim().toUpperCase(),
      exchange: newExchange,
      asset_type: 'EQUITY',
      shares: parseFloat(newShares),
      lot_size: newExchange === 'IDX' ? 100 : 1,
      cost_basis: parseFloat(newCostBasis),
      currency: newCurrency,
      purchase_date: new Date().toISOString().split('T')[0],
      sector: newSector,
      country: newCountry,
      fees: 0,
      notes: 'User logged lot',
      sleeve: newSleeve || null,
    }

    const updated = [newHolding, ...holdings]
    setHoldings(updated)
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated))
    setIsAddModalOpen(false)
    resetForm()
    void upsertPersistedHolding(newHolding).then(() => setIsCloudSynced(true)).catch(() => {})
    await runAnalysis(updated, baseCurrency)
  }

  // 4. Actions: Delete Position
  const handleDeletePosition = async (id: string) => {
    const updated = holdings.filter((h) => h.id !== id)
    setHoldings(updated)
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated))
    void deletePersistedHolding(id).catch(() => {})
    await runAnalysis(updated, baseCurrency)
  }

  // 5. Actions: Reset to Default Institutional Model Portfolio
  const handleResetToDefault = async () => {
    setIsLoading(true)
    try {
      let defaults: PortfolioHoldingItem[]
      try {
        defaults = await resetPersistedHoldings()
        setIsCloudSynced(true)
      } catch {
        defaults = await fetchDefaultPortfolio()
      }
      setHoldings(defaults)
      localStorage.setItem(STORAGE_KEY, JSON.stringify(defaults))
      await runAnalysis(defaults, baseCurrency)
    } catch (err) {
      console.error('Failed to reset portfolio:', err)
    } finally {
      setIsLoading(false)
    }
  }

  const resetForm = () => {
    setNewTicker('')
    setNewName('')
    setNewShares('')
    setNewCostBasis('')
    setNewSleeve('')
  }

  const isProfit = (analysis?.unrealized_pnl_base ?? 0) >= 0

  return (
    <div className="min-h-screen bg-[#09090b] text-[#f4f4f5] pb-24 md:pb-16">
      {/* Top Header */}
      <section className="border-b border-[#222226] bg-[#09090b] py-4">
        <div className="container mx-auto px-4 max-w-7xl">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <div className="text-[10px] uppercase font-mono tracking-widest text-[#71717a]">
                {layerEyebrow(layer, language)} · {language === 'id' ? `basis ${baseCurrency}` : `${baseCurrency} base`}
              </div>
              <div className="flex flex-wrap items-center gap-2 mt-0.5">
                <h1 className="text-xl md:text-2xl font-bold font-mono tracking-tight text-[#f4f4f5]">
                  {language === 'id' ? 'Portofolio' : 'Portfolio'}
                </h1>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#141418] text-[#a1a1aa] border border-[#222226] font-semibold uppercase">
                  {language === 'id' ? 'Pemantau Portofolio Multi-Mata Uang' : 'Multi-Currency Stock Watcher'}
                </span>
                {isSample ? (
                  <span
                    title={language === 'id' ? 'Portofolio contoh. Ubah atau tambahkan posisi untuk menjadikannya milik Anda.' : 'Sample portfolio. Edit or add a position to make it your own.'}
                    className="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-[#141418] text-[#a1a1aa] border border-[#222226] font-semibold uppercase"
                  >
                    {language === 'id' ? 'Contoh' : 'Sample'}
                  </span>
                ) : (
                  isCloudSynced && (
                    <span className="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-[#141418] text-emerald-400 border border-[#222226] font-semibold uppercase">
                      <Cloud className="h-3 w-3" />
                      {language === 'id' ? 'Tersinkron Cloud' : 'Cloud Synced'}
                    </span>
                  )
                )}
              </div>
            </div>

            {/* Quick Actions & Timeframe */}
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleResetToDefault}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded bg-[#141418] hover:bg-[#18181b] text-xs font-mono border border-[#222226] text-[#a1a1aa] hover:text-[#f4f4f5] transition-all"
                title="Restore the sample portfolio"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Model Demo</span>
              </button>

              <button
                type="button"
                onClick={() => setIsAddModalOpen(true)}
                // Not until the holdings have loaded: the load would replace a position added before it lands.
                disabled={isLoading}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded bg-[#f4f4f5] hover:bg-white text-[#09090b] text-xs font-mono font-bold transition-all disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Plus className="h-4 w-4" />
                <span>{language === 'id' ? 'Tambah Lot' : 'Add Position'}</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Main Container */}
      <main className="container mx-auto px-4 max-w-7xl py-6 space-y-6">
        {isLoading && (
          <div className="flex flex-col items-center justify-center min-h-[300px] text-[#71717a] font-mono gap-3">
            <RefreshCw className="h-6 w-6 animate-spin text-[#a1a1aa]" />
            <p className="text-xs">Computing multi-currency valuation and Stock vs. FX split...</p>
          </div>
        )}

        {!analysis && !isLoading && visibleCount === 0 && (
          <div className="py-16 text-center text-sm text-[#71717a]">
            {language === 'id'
              ? 'Belum ada kepemilikan di pasar ini. Tambahkan posisi atau buka layer Global.'
              : 'No holdings in this market yet. Add a position or open the Global layer.'}
          </div>
        )}

        {analysis && !isLoading && market && (
          /* P9: a market tab is a filtered view of the one portfolio: this market's holdings, their weights in the
             whole portfolio, and the market's share. Return, Stock vs FX, the line, sleeves, risk and allocation are
             whole-portfolio facts, so they are shown once, on Global. */
          <section className="grid grid-cols-1 sm:grid-cols-3 gap-3 font-mono">
            <div className="p-3.5 rounded-md bg-[#0f0f12] border border-[#222226]">
              <div className="text-[10px] uppercase tracking-wider text-[#71717a]">
                {language === 'id' ? `NILAI DI ${market}` : `VALUE IN ${market}`}
              </div>
              <p className="text-2xl font-bold text-[#f4f4f5] mt-1">
                {analysis.market_value_base != null ? formatCurrency(analysis.market_value_base, baseCurrency) : <NotConnected />}
              </p>
              <div className="text-[10px] text-[#71717a] mt-1.5 pt-1.5 border-t border-[#222226]">
                {analysis.holdings.length} {language === 'id' ? 'kepemilikan' : 'holdings'}
              </div>
            </div>
            <div className="p-3.5 rounded-md bg-[#0f0f12] border border-[#222226]">
              <div className="text-[10px] uppercase tracking-wider text-[#71717a]">
                {language === 'id' ? 'PORSI PORTOFOLIO' : 'SHARE OF PORTFOLIO'}
              </div>
              <p className="text-2xl font-bold text-[#f4f4f5] mt-1">
                {analysis.market_weight_percent != null ? (
                  <span data-testid="market-share">{analysis.market_weight_percent.toFixed(1)}%</span>
                ) : (
                  <NotConnected />
                )}
              </p>
              <div className="text-[10px] text-[#71717a] mt-1.5 pt-1.5 border-t border-[#222226]">
                {language === 'id' ? 'Bobot di tabel: terhadap seluruh portofolio' : 'Weights below: of the whole portfolio'}
              </div>
            </div>
            <Link
              href={layerHref('global', 'portfolio')}
              className="p-3.5 rounded-md bg-[#0f0f12] border border-[#222226] hover:border-[#3f3f46] text-xs text-[#a1a1aa] hover:text-[#f4f4f5] flex flex-col justify-center"
            >
              <span className="font-bold text-[#f4f4f5]">
                {language === 'id' ? 'Seluruh portofolio di Global →' : 'Whole portfolio on Global →'}
              </span>
              <span className="mt-1 text-[10px]">
                {language === 'id'
                  ? 'Imbal hasil, saham vs valas, kinerja, sleeve, risiko dan alokasi'
                  : 'Return, stock vs FX, performance, sleeves, risk and allocation'}
              </span>
            </Link>
          </section>
        )}

        {analysis && !isLoading && (
          <>
            {!market && (
            <>
            {/* 1. TOP SUMMARY CARDS (PERFORMANCE ATTRIBUTION & DIVIDENDS) */}
            <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {/* Total Value */}
              <div className="p-3.5 rounded-md bg-[#0f0f12] border border-[#222226]">
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717a]">
                    {language === 'id' ? 'NILAI' : 'VALUE'}
                  </span>
                </div>
                <p className="text-2xl font-bold font-mono text-[#f4f4f5]">
                  {formatCurrency(analysis.total_value_base, baseCurrency)}
                </p>
                <div className="text-[10px] font-mono text-[#71717a] mt-1.5 pt-1.5 border-t border-[#222226]">
                  {analysis.holdings.length} {language === 'id' ? 'kepemilikan' : 'holdings'}
                </div>
              </div>

              {/* Total Return */}
              <div className="p-3.5 rounded-md bg-[#0f0f12] border border-[#222226]">
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717a]">
                    {language === 'id' ? 'TOTAL IMBAL HASIL' : 'TOTAL RETURN'}
                  </span>
                </div>
                <p className={cn('text-2xl font-bold font-mono', isProfit ? 'text-emerald-400' : 'text-red-400')}>
                  {isProfit ? '+' : ''}{analysis.unrealized_pnl_percent.toFixed(1)}%
                </p>
                <div className="text-[10px] font-mono text-[#71717a] mt-1.5 pt-1.5 border-t border-[#222226]">
                  {analysis.benchmark_comparison.portfolio_1y_return_pct != null && analysis.benchmark_comparison.vwra_all_world_1y_return_pct != null
                    ? `1Y ${formatPercent(analysis.benchmark_comparison.portfolio_1y_return_pct)} · VWRA ${formatPercent(analysis.benchmark_comparison.vwra_all_world_1y_return_pct)}`
                    : language === 'id' ? 'Acuan 1Y: belum terhubung (riwayat harga kurang)' : 'Benchmark 1Y: not connected (price history missing)'}
                </div>
              </div>

              {/* Stock vs FX Split: From Stocks */}
              <div className="p-3.5 rounded-md bg-[#0f0f12] border border-[#222226]">
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717a]">
                    {language === 'id' ? 'DARI SAHAM' : 'FROM STOCKS'}
                  </span>
                  <span className="text-[9px] font-mono text-[#a1a1aa] font-semibold">{language === 'id' ? 'Saham vs Valas' : 'Stock vs. FX'}</span>
                </div>
                <p className={cn('text-2xl font-bold font-mono', analysis.total_stock_move_pnl_base >= 0 ? 'text-emerald-400' : 'text-red-400')}>
                  {formatPercent(analysis.total_stock_move_pnl_percent ?? 0)}
                </p>
                <div className="text-[10px] font-mono text-[#71717a] mt-1.5 pt-1.5 border-t border-[#222226] truncate">
                  {language === 'id' ? 'Pemisahan Saham vs. Valas · Gerak Saham' : 'Stock vs. FX Split · Stock Move'}
                </div>
              </div>

              {/* Stock vs FX Split: From FX (excluding fees) */}
              <div className="p-3.5 rounded-md bg-[#0f0f12] border border-[#222226]">
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717a]">
                    {language === 'id' ? 'DARI VALAS' : 'FROM FX'}
                  </span>
                </div>
                <p className={cn('text-2xl font-bold font-mono', analysis.total_fx_move_pnl_base >= 0 ? 'text-emerald-400' : 'text-red-400')}>
                  {formatPercent(analysis.total_fx_move_pnl_percent ?? 0)}
                </p>
                <div className="text-[10px] font-mono text-[#71717a] mt-1.5 pt-1.5 border-t border-[#222226] truncate">
                  {language === 'id'
                    ? `Dampak valas murni (Biaya: ${formatCurrency(analysis.total_fees_base || 0, baseCurrency)})`
                    : `Pure FX move (Fees: ${formatCurrency(analysis.total_fees_base || 0, baseCurrency)})`}
                </div>
              </div>
            </section>

            {/* P4: the line and the sleeves come from /portfolio/analyze (sleeves: the Group model, whole portfolio) */}
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-3">
              <PerformancePanel points={analysis.performance ?? []} benchmark={analysis.performance_benchmark} isId={language === 'id'} />
              <SleevesPanel sleeves={analysis.sleeves ?? []} isId={language === 'id'} />
            </section>

            {/* 2. STOCK VS FX SPLIT & CONCENTRATION CAPS */}
            <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
              {/* Stock vs FX & Fee Isolation Summary */}
              <div className="p-4 rounded-md bg-[#0f0f12] border border-[#222226] flex flex-col justify-between col-span-1 lg:col-span-2">
                <div>
                  <div className="flex items-center justify-between">
                    <h3 className="font-mono font-bold text-xs uppercase tracking-wider text-[#f4f4f5]">
                      {language === 'id'
                        ? 'Pemisahan Kontribusi Saham vs. Valas'
                        : 'Stock vs. FX Contribution Breakdown'}
                    </h3>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded border font-semibold bg-emerald-500/10 text-emerald-400 border-emerald-500/30">
                      {baseCurrency} VALUATION
                    </span>
                  </div>
                  <p className="text-xs font-mono text-[#71717a] mt-2">
                    {language === 'id'
                      ? 'Selisih P&L dipisahkan antara pergerakan harga saham lokal dan pergerakan kurs mata uang; biaya broker dicatat terpisah.'
                      : 'Unrealized P&L is split between local price performance and currency translation; transaction fees are isolated from FX impact.'}
                  </p>
                </div>

                <div className="mt-4 pt-3 border-t border-[#222226] grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
                  <div>
                    <span className="text-[#71717a] text-[10px]">Cost Basis</span>
                    <p className="font-bold text-[#f4f4f5]">{formatCurrency(analysis.total_cost_base, baseCurrency)}</p>
                  </div>
                  <div>
                    <span className="text-[#71717a] text-[10px]">Local Stock Move</span>
                    <p className={cn('font-bold', analysis.total_stock_move_pnl_base >= 0 ? 'text-emerald-400' : 'text-red-400')}>
                      {analysis.total_stock_move_pnl_base >= 0 ? '+' : ''}
                      {formatCurrency(analysis.total_stock_move_pnl_base, baseCurrency)}
                    </p>
                  </div>
                  <div>
                    <span className="text-[#71717a] text-[10px]">Pure FX Move</span>
                    <p className={cn('font-bold', analysis.total_fx_move_pnl_base >= 0 ? 'text-emerald-400' : 'text-red-400')}>
                      {analysis.total_fx_move_pnl_base >= 0 ? '+' : ''}
                      {formatCurrency(analysis.total_fx_move_pnl_base, baseCurrency)}
                    </p>
                  </div>
                  <div>
                    <span className="text-[#71717a] text-[10px]">Isolated Fees</span>
                    <p className="font-bold text-[#a1a1aa]">
                      {formatCurrency(analysis.total_fees_base || 0, baseCurrency)}
                    </p>
                  </div>
                </div>
              </div>

              {/* Governance & Risk Caps (8% Warning, 12% Trim) */}
              <div className="p-4 rounded-md bg-[#0f0f12] border border-[#222226] flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-amber-400" />
                    <h3 className="font-mono font-bold text-xs uppercase tracking-wider text-[#f4f4f5]">
                      {language === 'id' ? 'Batas Risiko (8% Cap / 12% Trim)' : 'Position Caps & Risk Metrics'}
                    </h3>
                  </div>

                  <div className="mt-3 space-y-1.5">
                    {analysis.risk.position_cap_warnings.length > 0 ? (
                      analysis.risk.position_cap_warnings.map((warn, i) => (
                        <div
                          key={i}
                          className="text-[11px] font-mono px-2 py-1 rounded bg-[#141418] border border-amber-500/30 text-amber-400"
                        >
                          {warn}
                        </div>
                      ))
                    ) : (
                      <p className="text-xs font-mono text-emerald-400">
                        ✓ All positions within institutional 8% concentration limit.
                      </p>
                    )}
                  </div>
                </div>

                <div className="mt-4 pt-3 border-t border-[#222226] grid grid-cols-2 gap-2 text-xs font-mono">
                  <div>
                    <span className="text-[#71717a] text-[10px]">Beta (vs VWRA)</span>
                    <p className="font-bold text-[#f4f4f5]">
                      {analysis.risk.portfolio_beta !== null ? analysis.risk.portfolio_beta.toFixed(2) : <NotConnected />}
                    </p>
                  </div>
                  <div>
                    <span className="text-[#71717a] text-[10px]">Annualized Volatility</span>
                    <p className="font-bold text-[#f4f4f5]">
                      {analysis.risk.annualized_volatility !== null ? `${analysis.risk.annualized_volatility.toFixed(1)}%` : <NotConnected />}
                    </p>
                  </div>
                </div>
              </div>
            </section>

            {/* 3. ALLOCATION BREAKDOWNS (SECTOR / COUNTRY / CURRENCY) */}
            <section className="p-4 rounded-md bg-[#0f0f12] border border-[#222226] space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <PieChart className="h-4 w-4 text-[#a1a1aa]" />
                  <h3 className="font-mono font-bold text-sm tracking-wider uppercase text-[#f4f4f5]">
                    {language === 'id' ? 'Alokasi Portofolio' : 'Asset Allocation Breakdown'}
                  </h3>
                </div>

                <div className="flex items-center gap-1 bg-[#09090b] p-1 rounded border border-[#222226]">
                  <button
                    type="button"
                    onClick={() => setAllocationTab('SECTOR')}
                    className={cn(
                      'px-2.5 py-1 text-xs font-mono rounded transition-all',
                      allocationTab === 'SECTOR'
                        ? 'bg-[#f4f4f5] text-[#09090b] font-bold'
                        : 'text-[#71717a] hover:text-[#f4f4f5]'
                    )}
                  >
                    <span className="flex items-center gap-1">
                      <Layers className="h-3 w-3" /> Sector
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setAllocationTab('COUNTRY')}
                    className={cn(
                      'px-2.5 py-1 text-xs font-mono rounded transition-all',
                      allocationTab === 'COUNTRY'
                        ? 'bg-[#f4f4f5] text-[#09090b] font-bold'
                        : 'text-[#71717a] hover:text-[#f4f4f5]'
                    )}
                  >
                    <span className="flex items-center gap-1">
                      <Globe2 className="h-3 w-3" /> Country
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setAllocationTab('CURRENCY')}
                    className={cn(
                      'px-2.5 py-1 text-xs font-mono rounded transition-all',
                      allocationTab === 'CURRENCY'
                        ? 'bg-[#f4f4f5] text-[#09090b] font-bold'
                        : 'text-[#71717a] hover:text-[#f4f4f5]'
                    )}
                  >
                    <span className="flex items-center gap-1">
                      <Coins className="h-3 w-3" /> Currency
                    </span>
                  </button>
                </div>
              </div>

              {/* Progress Bar Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {Object.entries(
                  allocationTab === 'SECTOR'
                    ? analysis.allocation.by_sector
                    : allocationTab === 'COUNTRY'
                    ? analysis.allocation.by_country
                    : analysis.allocation.by_currency
                ).map(([key, weight]) => (
                  <div key={key} className="p-2.5 rounded bg-[#141418] border border-[#222226] space-y-1.5">
                    <div className="flex items-center justify-between text-xs font-mono">
                      <span className="font-semibold text-[#f4f4f5]">{key}</span>
                      <span className="text-[#f4f4f5] font-bold">{weight.toFixed(1)}%</span>
                    </div>
                    <div className="h-1.5 w-full bg-[#1c1c21] rounded-full overflow-hidden">
                      <div
                        className="h-full bg-[#a1a1aa] rounded-full transition-all duration-500"
                        style={{ width: `${Math.min(100, weight)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </section>

            </>
            )}

            {/* 4. HOLDINGS DESK (RESPONSIVE TABLE FOR DESKTOP / CARDS FOR MOBILE) */}
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Briefcase className="h-4 w-4 text-[#a1a1aa]" />
                  <h3 className="font-mono font-bold text-sm tracking-wider uppercase text-[#f4f4f5]">
                    {language === 'id' ? 'Daftar Posisi Saham & ETF' : 'Holdings & Lot Execution Records'}
                  </h3>
                </div>
                <span className="text-[10px] font-mono text-[#71717a]">
                  {analysis.holdings.length} {language === 'id' ? 'Aset Terdaftar' : 'Tracked Holdings'}
                </span>
              </div>

              {/* Desktop Table View */}
              <div className="hidden md:block overflow-x-auto rounded-md border border-[#222226] bg-[#0f0f12]">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-[#222226] bg-[#141418] text-[10px] font-mono text-[#71717a] uppercase tracking-wider">
                      <th className="py-3 px-4">Instrument</th>
                      <th className="py-3 px-3 text-right">Shares / Lots</th>
                      <th className="py-3 px-3 text-right">Cost Basis</th>
                      <th className="py-3 px-3 text-right">Current Price</th>
                      <th className="py-3 px-4 text-right">Current Value ({baseCurrency})</th>
                      <th className="py-3 px-3 text-right">Stock Move</th>
                      <th className="py-3 px-3 text-right">FX Move</th>
                      <th className="py-3 px-4 text-right">Total P&L</th>
                      <th className="py-3 px-3 text-center">Weight</th>
                      <th className="py-3 px-3 text-center">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#222226]/70 text-xs font-mono">
                    {analysis.holdings.map((p) => {
                      const posProfit = p.unrealized_pnl_base >= 0
                      return (
                        <tr key={p.holding.id} className="hover:bg-[#141418] transition-colors">
                          <td className="py-3 px-4">
                            <div className="flex items-center gap-2">
                              <span className="font-bold text-[#f4f4f5]">{p.holding.ticker}</span>
                              <span className="text-[9px] px-1.5 py-0.2 rounded bg-[#18181b] text-[#71717a] border border-[#27272a]">
                                {p.holding.exchange}
                              </span>
                            </div>
                            <p className="text-[10px] text-[#71717a] truncate max-w-[150px]">
                              {p.holding.company_name}
                            </p>
                          </td>

                          <td className="py-3 px-3 text-right text-[#f4f4f5]">
                            {formatNumber(p.holding.shares, 0)}
                          </td>

                          <td className="py-3 px-3 text-right text-[#71717a]">
                            {formatCurrency(p.holding.cost_basis, p.holding.currency)}
                          </td>

                          <td className="py-3 px-3 text-right text-[#f4f4f5] font-semibold">
                            {formatCurrency(p.current_price, p.holding.currency)}
                          </td>

                          <td className="py-3 px-4 text-right text-[#f4f4f5] font-bold">
                            {formatCurrency(p.current_value_base, baseCurrency)}
                          </td>

                          <td
                            className={cn(
                              'py-3 px-3 text-right font-semibold',
                              p.stock_return_pct >= 0 ? 'text-emerald-400' : 'text-red-400'
                            )}
                          >
                            {p.stock_return_pct >= 0 ? '+' : ''}
                            {p.stock_return_pct.toFixed(2)}%
                          </td>

                          <td
                            className={cn(
                              'py-3 px-3 text-right font-semibold',
                              p.fx_return_pct >= 0 ? 'text-emerald-400' : 'text-red-400'
                            )}
                          >
                            {p.fx_return_pct >= 0 ? '+' : ''}
                            {p.fx_return_pct.toFixed(2)}%
                          </td>

                          <td
                            className={cn(
                              'py-3 px-4 text-right font-bold',
                              posProfit ? 'text-emerald-400' : 'text-red-400'
                            )}
                          >
                            {posProfit ? '+' : ''}
                            {p.unrealized_pnl_percent.toFixed(2)}%
                            <div className="text-[10px] font-normal text-[#71717a]">
                              {posProfit ? '+' : ''}
                              {formatCurrency(p.unrealized_pnl_base, baseCurrency)}
                            </div>
                          </td>

                          <td className="py-3 px-3 text-center">
                            <span
                              className={cn(
                                'px-2 py-0.5 rounded text-[10px] font-bold',
                                p.is_above_12pct_trim
                                  ? 'bg-red-500/10 text-red-400 border border-red-500/30'
                                  : p.is_above_8pct_cap
                                  ? 'bg-amber-500/10 text-amber-400 border border-amber-500/30'
                                  : 'text-[#f4f4f5]'
                              )}
                            >
                              {p.weight_percent.toFixed(1)}%
                            </span>
                          </td>

                          <td className="py-3 px-3 text-center">
                            <button
                              type="button"
                              onClick={() => handleDeletePosition(p.holding.id)}
                              className="p-1 rounded text-[#71717a] hover:text-red-400 hover:bg-[#18181b] transition-all"
                              title="Delete position"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>

              {/* Mobile Card List View */}
              <div className="grid grid-cols-1 gap-3 md:hidden">
                {analysis.holdings.map((p) => {
                  const posProfit = p.unrealized_pnl_base >= 0
                  return (
                    <div
                      key={p.holding.id}
                      className="p-3.5 rounded-md bg-[#0f0f12] border border-[#222226] space-y-3"
                    >
                      <div className="flex items-start justify-between">
                        <div>
                          <div className="flex items-center gap-1.5">
                            <span className="font-bold text-sm text-[#f4f4f5]">{p.holding.ticker}</span>
                            <span className="text-[9px] px-1.5 py-0.2 rounded bg-[#18181b] text-[#71717a] border border-[#27272a]">
                              {p.holding.exchange}
                            </span>
                          </div>
                          <p className="text-xs text-[#71717a] font-mono mt-0.5">{p.holding.company_name}</p>
                        </div>

                        <button
                          type="button"
                          onClick={() => handleDeletePosition(p.holding.id)}
                          className="p-1 rounded text-[#71717a] hover:text-red-400 transition-colors"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>

                      <div className="grid grid-cols-2 gap-2 text-xs font-mono pt-2 border-t border-[#222226]">
                        <div>
                          <span className="text-[10px] text-[#71717a]">Holdings</span>
                          <p className="font-semibold text-[#f4f4f5]">
                            {formatNumber(p.holding.shares, 0)} @ {formatCurrency(p.holding.cost_basis, p.holding.currency)}
                          </p>
                        </div>
                        <div className="text-right">
                          <span className="text-[10px] text-[#71717a]">Current Value ({baseCurrency})</span>
                          <p className="font-bold text-[#f4f4f5]">
                            {formatCurrency(p.current_value_base, baseCurrency)}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center justify-between text-xs font-mono pt-2 border-t border-[#222226]">
                        <div>
                          <span className="text-[10px] text-[#71717a]">Stock / FX Return</span>
                          <p className="font-semibold">
                            <span className={p.stock_return_pct >= 0 ? 'text-emerald-400' : 'text-red-400'}>
                              {p.stock_return_pct >= 0 ? '+' : ''}
                              {p.stock_return_pct.toFixed(1)}%
                            </span>{' '}
                            /{' '}
                            <span className={p.fx_return_pct >= 0 ? 'text-emerald-400' : 'text-red-400'}>
                              {p.fx_return_pct >= 0 ? '+' : ''}
                              {p.fx_return_pct.toFixed(1)}%
                            </span>
                          </p>
                        </div>

                        <div className="text-right">
                          <span className="text-[10px] text-[#71717a]">Total P&L</span>
                          <p className={cn('font-bold', posProfit ? 'text-emerald-400' : 'text-red-400')}>
                            {posProfit ? '+' : ''}
                            {p.unrealized_pnl_percent.toFixed(2)}% ({formatCurrency(p.unrealized_pnl_base, baseCurrency)})
                          </p>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            </section>
          </>
        )}
      </main>

      {/* 5. ADD POSITION MODAL */}
      {isAddModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-md bg-[#0f0f12] border border-[#27272a] p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between border-b border-[#222226] pb-3">
              <h3 className="font-mono font-bold text-sm uppercase text-[#f4f4f5]">
                {language === 'id' ? 'Tambah Posisi Saham / ETF' : 'Add Position Lot'}
              </h3>
              <button
                type="button"
                onClick={() => setIsAddModalOpen(false)}
                className="text-[#71717a] hover:text-[#f4f4f5] font-mono text-sm"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleAddPosition} className="space-y-3 font-mono text-xs">
              <div>
                <label className="text-[#71717a] block mb-1">Ticker Symbol</label>
                <input
                  type="text"
                  placeholder="e.g. NVDA, D05.SI, BBCA.JK, CSPX.L"
                  value={newTicker}
                  onChange={(e) => setNewTicker(e.target.value)}
                  className="w-full px-3 py-2 rounded bg-[#09090b] border border-[#27272a] text-[#f4f4f5] focus:outline-none focus:border-[#f4f4f5]"
                  required
                />
              </div>

              <div>
                <label className="text-[#71717a] block mb-1">Company / ETF Name</label>
                <input
                  type="text"
                  placeholder="e.g. NVIDIA Corporation"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full px-3 py-2 rounded bg-[#09090b] border border-[#27272a] text-[#f4f4f5] focus:outline-none focus:border-[#f4f4f5]"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-[#71717a] block mb-1">Exchange</label>
                  <select
                    value={newExchange}
                    onChange={(e) => {
                      setNewExchange(e.target.value)
                      if (e.target.value === 'SGX') {
                        setNewCurrency('SGD')
                        setNewCountry('SG')
                      } else if (e.target.value === 'IDX') {
                        setNewCurrency('IDR')
                        setNewCountry('ID')
                      } else if (e.target.value === 'LSE') {
                        setNewCurrency('USD')
                        setNewCountry('IE')
                      } else {
                        setNewCurrency('USD')
                        setNewCountry('US')
                      }
                    }}
                    className="w-full px-3 py-2 rounded bg-[#09090b] border border-[#27272a] text-[#f4f4f5] focus:outline-none focus:border-[#f4f4f5]"
                  >
                    <option value="US">US (NYSE / NASDAQ)</option>
                    <option value="SGX">SGX (Singapore)</option>
                    <option value="IDX">IDX (Indonesia)</option>
                    <option value="LSE">LSE (London UCITS)</option>
                  </select>
                </div>

                <div>
                  <label className="text-[#71717a] block mb-1">Currency</label>
                  <select
                    value={newCurrency}
                    onChange={(e) => setNewCurrency(e.target.value)}
                    className="w-full px-3 py-2 rounded bg-[#09090b] border border-[#27272a] text-[#f4f4f5] focus:outline-none focus:border-[#f4f4f5]"
                  >
                    <option value="USD">USD ($)</option>
                    <option value="SGD">SGD (S$)</option>
                    <option value="IDR">IDR (Rp)</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-[#71717a] block mb-1">Shares Count</label>
                  <input
                    type="number"
                    step="any"
                    placeholder="e.g. 100"
                    value={newShares}
                    onChange={(e) => setNewShares(e.target.value)}
                    className="w-full px-3 py-2 rounded bg-[#09090b] border border-[#27272a] text-[#f4f4f5] focus:outline-none focus:border-[#f4f4f5]"
                    required
                  />
                </div>

                <div>
                  <label className="text-[#71717a] block mb-1">Cost Basis per Share</label>
                  <input
                    type="number"
                    step="any"
                    placeholder="e.g. 115.00"
                    value={newCostBasis}
                    onChange={(e) => setNewCostBasis(e.target.value)}
                    className="w-full px-3 py-2 rounded bg-[#09090b] border border-[#27272a] text-[#f4f4f5] focus:outline-none focus:border-[#f4f4f5]"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="text-[#71717a] block mb-1">{language === 'id' ? 'Sleeve (model Group)' : 'Sleeve (Group model)'}</label>
                <select
                  value={newSleeve}
                  onChange={(e) => setNewSleeve(e.target.value as SleeveKey | '')}
                  className="w-full px-3 py-2 rounded bg-[#09090b] border border-[#27272a] text-[#f4f4f5] focus:outline-none focus:border-[#f4f4f5]"
                >
                  <option value="">{language === 'id' ? 'Otomatis: saham ke Conviction, ETF ke Core' : 'By type: stocks to Conviction, ETFs to Core'}</option>
                  <option value="core">Core</option>
                  <option value="conviction">Conviction</option>
                  <option value="trend">Trend</option>
                  <option value="trading_lab">Trading lab</option>
                  <option value="dry_powder">Dry powder</option>
                </select>
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-[#222226]">
                <button
                  type="button"
                  onClick={() => setIsAddModalOpen(false)}
                  className="px-4 py-2 rounded bg-[#18181b] border border-[#27272a] text-[#a1a1aa] hover:text-[#f4f4f5]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded bg-[#f4f4f5] text-[#09090b] font-bold hover:bg-white"
                >
                  Save Position
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
