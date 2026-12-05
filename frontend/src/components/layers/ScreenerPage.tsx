'use client'

import { useMemo, useState } from 'react'
import { ErrorState, LayerHeader, LoadingRows, Panel, Segmented, StockTable } from '@/components/layers/shared'
import { useScreener } from '@/hooks/useLayerData'
import type { ScreenerFilters } from '@/lib/api'
import type { Layer } from '@/lib/markets'
import { useUIStore } from '@/stores/useUIStore'

interface Preset {
  id: string
  label: { en: string; id: string }
  filters: ScreenerFilters
}

const OFF_HIGHS: Preset = { id: 'off-highs', label: { en: '20%+ below high', id: '20%+ di bawah puncak' }, filters: { maxFromHigh: -20 } }

const PRESETS: Record<Layer, Preset[]> = {
  global: [
    OFF_HIGHS,
    { id: 'up', label: { en: 'Up 2%+ today', id: 'Naik 2%+ hari ini' }, filters: { minChange: 2 } },
    { id: 'fin', label: { en: 'Financials', id: 'Keuangan' }, filters: { sector: 'Financials' } },
  ],
  us: [
    { id: 'beaten', label: { en: 'Beaten-down megacaps', id: 'Megacap tertekan' }, filters: { maxFromHigh: -20 } },
    { id: 'tech', label: { en: 'Technology', id: 'Teknologi' }, filters: { sector: 'Technology' } },
    { id: 'up', label: { en: 'Up today', id: 'Naik hari ini' }, filters: { minChange: 0 } },
  ],
  sgx: [
    { id: 'banks', label: { en: 'Banks & exchange', id: 'Bank & bursa' }, filters: { sector: 'Financials' } },
    { id: 'reits', label: { en: 'REITs', id: 'REIT' }, filters: { sector: 'Real Estate' } },
    { id: 'off', label: { en: '15%+ below high', id: '15%+ di bawah puncak' }, filters: { maxFromHigh: -15 } },
  ],
  idx: [
    { id: 'banks', label: { en: 'Banks', id: 'Perbankan' }, filters: { sector: 'Financials' } },
    { id: 'energy', label: { en: 'Coal & energy', id: 'Batu bara & energi' }, filters: { sector: 'Energy' } },
    OFF_HIGHS,
  ],
}

type FromHigh = 'any' | '-10' | '-20' | '-30'
type MinChange = 'any' | '0' | '2'

export function ScreenerPage({ layer }: { layer: Layer }) {
  const language = useUIStore((s) => s.language)
  const isId = language === 'id'
  const presets = PRESETS[layer]

  const [fromHigh, setFromHigh] = useState<FromHigh>('any')
  const [minChange, setMinChange] = useState<MinChange>('any')
  const [sector, setSector] = useState<string>('')

  const filters: ScreenerFilters = {
    maxFromHigh: fromHigh === 'any' ? null : Number(fromHigh),
    minChange: minChange === 'any' ? null : Number(minChange),
    sector: sector || null,
  }

  const universe = useScreener(layer)
  const screen = useScreener(layer, filters)
  const sectors = useMemo(
    () => Array.from(new Set((universe.data?.rows ?? []).map((r) => r.sector))).sort(),
    [universe.data]
  )

  const applyPreset = (p: Preset) => {
    setFromHigh(p.filters.maxFromHigh != null ? (String(p.filters.maxFromHigh) as FromHigh) : 'any')
    setMinChange(p.filters.minChange != null ? (String(p.filters.minChange) as MinChange) : 'any')
    setSector(p.filters.sector ?? '')
  }
  const activePreset = presets.find(
    (p) =>
      (p.filters.maxFromHigh ?? null) === filters.maxFromHigh &&
      (p.filters.minChange ?? null) === filters.minChange &&
      (p.filters.sector ?? null) === filters.sector
  )

  // Values that are not one of the select options (e.g. preset -15) still need a visible option.
  const fromHighOptions: { value: FromHigh; label: string }[] = [
    { value: 'any', label: isId ? 'Semua' : 'Any' },
    { value: '-10', label: '≤ −10%' },
    { value: '-20', label: '≤ −20%' },
    { value: '-30', label: '≤ −30%' },
  ]
  if (!fromHighOptions.some((o) => o.value === fromHigh)) fromHighOptions.push({ value: fromHigh, label: `≤ ${fromHigh}%` })

  return (
    <div className="space-y-5 pb-16">
      <LayerHeader
        layer={layer}
        title="Screener"
        right={
          <div className="flex flex-wrap gap-1.5">
            {presets.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => applyPreset(p)}
                aria-pressed={activePreset?.id === p.id}
                className={
                  activePreset?.id === p.id
                    ? 'rounded-md bg-[#f4f4f5] px-2.5 py-1 text-[13px] font-medium text-[#09090b]'
                    : 'rounded-md border border-[#222226] px-2.5 py-1 text-[13px] text-[#a1a1aa] hover:text-[#f4f4f5]'
                }
              >
                {p.label[language] ?? p.label.en}
              </button>
            ))}
          </div>
        }
      />

      <div className="flex flex-wrap items-end gap-4 text-xs text-[#71717a]">
        <label className="space-y-1">
          <span className="block">{isId ? 'Jarak dari puncak 52 minggu' : 'Distance from 52-week high'}</span>
          <select
            value={fromHigh}
            onChange={(e) => setFromHigh(e.target.value as FromHigh)}
            className="h-8 rounded-md border border-[#222226] bg-[#0f0f12] px-2 text-[13px] text-[#e4e4e7]"
          >
            {fromHighOptions.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <div className="space-y-1">
          <span className="block">{isId ? 'Perubahan 1D minimum' : 'Minimum 1D change'}</span>
          <Segmented
            label={isId ? 'Perubahan 1D minimum' : 'Minimum 1D change'}
            value={minChange}
            onChange={setMinChange}
            options={[
              { value: 'any', label: isId ? 'Semua' : 'Any' },
              { value: '0', label: '≥ 0%' },
              { value: '2', label: '≥ +2%' },
            ]}
          />
        </div>
        <label className="space-y-1">
          <span className="block">{isId ? 'Sektor' : 'Sector'}</span>
          <select
            value={sector}
            onChange={(e) => setSector(e.target.value)}
            className="h-8 rounded-md border border-[#222226] bg-[#0f0f12] px-2 text-[13px] text-[#e4e4e7]"
          >
            <option value="">{isId ? 'Semua sektor' : 'All sectors'}</option>
            {sectors.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
      </div>

      <Panel
        eyebrow={
          screen.data
            ? isId
              ? `${screen.data.rows.length} dari ${screen.data.universe_size} saham lolos · diurutkan dari yang paling jauh di bawah puncak`
              : `${screen.data.rows.length} of ${screen.data.universe_size} names pass · sorted by distance below high`
            : undefined
        }
        title={activePreset ? activePreset.label[language] ?? activePreset.label.en : isId ? 'Hasil filter' : 'Results'}
      >
        {screen.isError ? (
          <ErrorState onRetry={() => screen.refetch()} />
        ) : screen.isLoading ? (
          <LoadingRows rows={8} />
        ) : (
          <StockTable
            rows={screen.data?.rows ?? []}
            showMarket={layer === 'global'}
            emptyText={isId ? 'Tidak ada saham yang cocok dengan filter ini.' : 'No names match these filters.'}
          />
        )}
      </Panel>
    </div>
  )
}
