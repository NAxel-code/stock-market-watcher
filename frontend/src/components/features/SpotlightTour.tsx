'use client'

import React, { useState, useEffect, useCallback, useSyncExternalStore } from 'react'
import { createPortal } from 'react-dom'
import {
  X,
  ChevronRight,
  ChevronLeft,
  Check,
  Sparkles,
  Compass,
  Lightbulb,
} from 'lucide-react'

export interface TourStep {
  targetId: string
  badge: string
  title: string
  description: string
  hint: string
}

export const TOUR_STEPS: TourStep[] = [
  {
    targetId: 'tour-layer-pills',
    badge: 'Step 1 of 5',
    title: 'Pick a market layer',
    description:
      'Global combines the US, SGX and IDX. Pick US, SGX or IDX to see one market on its own. Every page (news, screener, calendar, macro, portfolio, watchlist) follows the layer you choose.',
    hint: '💡 Your last layer is remembered, so the homepage opens where you left off.',
  },
  {
    targetId: 'tour-page-tabs',
    badge: 'Step 2 of 5',
    title: 'Pages for this layer',
    description:
      'Overview, Movers, Sectors, Screener, Map, Calendar, News, Macro, Models, Portfolio and Watchlist. Switching layer keeps you on the same page.',
    hint: '💡 The address bar shows the layer and page, so links can be shared.',
  },
  {
    targetId: 'tour-market-status',
    badge: 'Step 3 of 5',
    title: 'Session status',
    description:
      'Shows whether each exchange is open, using its own local hours: NYSE/Nasdaq (New York), SGX (Singapore) and IDX (Jakarta), including lunch breaks.',
    hint: '💡 A green dot means the session is live.',
  },
  {
    targetId: 'tour-search-command',
    badge: 'Step 4 of 5',
    title: 'Ticker search (Ctrl+K / Cmd+K)',
    description: 'Open the command palette from any page and type a ticker or company name.',
    hint: '💡 IDX tickers end in .JK (BBCA.JK), SGX tickers end in .SI (D05.SI), US tickers have no suffix (AAPL).',
  },
  {
    targetId: 'tour-market-summary',
    badge: 'Step 5 of 5',
    title: 'Market summary',
    description:
      'The benchmark index for each market, with the day’s biggest moves. On Global you see all three markets side by side.',
    hint: '💡 Click a market card to open that layer.',
  },
]

interface SpotlightTourProps {
  isActive: boolean
  onClose: () => void
}

const emptySubscribe = () => () => {}

export function SpotlightTour({ isActive, onClose }: SpotlightTourProps) {
  const mounted = useSyncExternalStore(emptySubscribe, () => true, () => false)
  const [currentStep, setCurrentStep] = useState(0)
  const [targetRect, setTargetRect] = useState<DOMRect | null>(null)

  // Scroll target element into view once when active or step changes
  const scrollToTarget = useCallback(() => {
    if (!isActive) return
    const step = TOUR_STEPS[currentStep]
    const el = document.getElementById(step.targetId)
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }, [isActive, currentStep])

  // Update bounding box coordinates on scroll/resize without re-triggering scroll
  const updateRectOnly = useCallback(() => {
    if (!isActive) {
      setTargetRect(null)
      return
    }
    const step = TOUR_STEPS[currentStep]
    const el = document.getElementById(step.targetId)
    if (el) {
      setTargetRect(el.getBoundingClientRect())
    } else {
      setTargetRect(null)
    }
  }, [isActive, currentStep])

  useEffect(() => {
    if (isActive) {
      scrollToTarget()
      const raf = requestAnimationFrame(updateRectOnly)
      const timer = setTimeout(updateRectOnly, 350)
      window.addEventListener('resize', updateRectOnly)
      window.addEventListener('scroll', updateRectOnly)
      return () => {
        cancelAnimationFrame(raf)
        clearTimeout(timer)
        window.removeEventListener('resize', updateRectOnly)
        window.removeEventListener('scroll', updateRectOnly)
      }
    }
    const rafReset = requestAnimationFrame(() => setTargetRect(null))
    return () => cancelAnimationFrame(rafReset)
  }, [isActive, currentStep, scrollToTarget, updateRectOnly])

  // Keyboard Navigation: Escape, ArrowLeft, ArrowRight
  useEffect(() => {
    if (!isActive) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose()
      } else if (e.key === 'ArrowRight' || e.key === 'Enter') {
        if (currentStep < TOUR_STEPS.length - 1) {
          setCurrentStep((prev) => prev + 1)
        } else {
          try {
            localStorage.setItem('stockpulse_has_seen_tour', 'true')
          } catch {
            // ignore
          }
          onClose()
        }
      } else if (e.key === 'ArrowLeft') {
        if (currentStep > 0) {
          setCurrentStep((prev) => prev - 1)
        }
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isActive, currentStep, onClose])

  if (!isActive || !mounted) return null

  const handleNext = () => {
    if (currentStep < TOUR_STEPS.length - 1) {
      setCurrentStep((prev) => prev + 1)
    } else {
      try {
        localStorage.setItem('stockpulse_has_seen_tour', 'true')
      } catch {
        // ignore
      }
      onClose()
    }
  }

  const handlePrev = () => {
    if (currentStep > 0) {
      setCurrentStep((prev) => prev - 1)
    }
  }

  const step = TOUR_STEPS[currentStep]

  return createPortal(
    <div className="fixed inset-0 z-[100] overflow-hidden pointer-events-auto">
      {/* Dark Translucent Backdrop with Cutout */}
      {targetRect ? (
        <>
          <div
            onClick={onClose}
            className="fixed inset-0 z-40"
            aria-hidden="true"
          />
          <div
            style={{
              top: `${Math.max(0, targetRect.top - 6)}px`,
              left: `${Math.max(0, targetRect.left - 6)}px`,
              width: `${targetRect.width + 12}px`,
              height: `${targetRect.height + 12}px`,
              boxShadow: '0 0 0 9999px rgba(0, 0, 0, 0.75)',
            }}
            className="fixed pointer-events-none rounded-xl ring-2 sm:ring-4 ring-blue-500 shadow-[0_0_80px_rgba(59,130,246,0.65)] transition-all duration-300 z-40"
          >
            <span className="absolute -top-7 left-2 flex items-center gap-1.5 rounded-md bg-blue-600 px-2 py-0.5 text-[10px] font-bold text-white shadow-lg">
              <Sparkles className="h-3 w-3" />
              <span>{step.badge}</span>
            </span>
          </div>
        </>
      ) : (
        <div
          onClick={onClose}
          className="fixed inset-0 bg-black/75 backdrop-blur-[2px] transition-opacity duration-300 z-40"
        />
      )}

      {/* Floating Spotlight Card */}
      <div className="fixed inset-x-3 bottom-5 sm:inset-x-auto sm:bottom-8 sm:left-1/2 sm:-translate-x-1/2 z-50 w-full sm:max-w-xl">
        <div className="rounded-2xl border border-zinc-700/90 bg-zinc-950/95 p-5 shadow-2xl backdrop-blur-xl animate-in zoom-in-95 duration-200 text-zinc-100">
          {/* Card Header */}
          <div className="flex items-center justify-between mb-2">
            <span className="rounded-md bg-blue-500/10 px-2.5 py-0.5 text-[11px] font-mono font-medium text-blue-400 border border-blue-500/20">
              {step.badge}
            </span>
            <div className="flex items-center gap-2">
              <span className="text-[11px] font-mono text-zinc-400">
                {currentStep + 1} / {TOUR_STEPS.length}
              </span>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close tour"
                className="p-1 rounded-lg text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Title & Description */}
          <h3 className="text-sm sm:text-base font-bold text-zinc-100 flex items-center gap-2">
            <Compass className="h-4 w-4 text-blue-400 shrink-0" />
            <span>{step.title}</span>
          </h3>
          <p className="mt-1.5 text-xs text-zinc-300 leading-relaxed">
            {step.description}
          </p>

          {/* Pro Tip Box */}
          <div className="mt-3 rounded-xl border border-zinc-800 bg-zinc-900/80 p-2.5 text-[11px] text-zinc-300">
            {step.hint}
          </div>

          {/* Card Footer: Step Dots and Buttons */}
          <div className="mt-4 pt-3 border-t border-zinc-800/80 flex items-center justify-between">
            {/* Step Dots */}
            <div className="flex items-center gap-1.5">
              {TOUR_STEPS.map((_, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => setCurrentStep(idx)}
                  className={`h-1.5 rounded-full transition-all ${
                    currentStep === idx
                      ? 'w-6 bg-blue-500'
                      : 'w-1.5 bg-zinc-700 hover:bg-zinc-500'
                  }`}
                  aria-label={`Go to step ${idx + 1}`}
                />
              ))}
            </div>

            {/* Navigation Buttons */}
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="text-xs text-zinc-400 hover:text-zinc-200 px-2.5 py-1.5 rounded-lg transition-colors"
              >
                Skip
              </button>

              {currentStep > 0 && (
                <button
                  type="button"
                  onClick={handlePrev}
                  className="flex items-center gap-1 rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-1.5 text-xs font-semibold text-zinc-200 hover:bg-zinc-700 transition"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                  <span>Back</span>
                </button>
              )}

              <button
                type="button"
                onClick={handleNext}
                className="flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-1.5 text-xs font-bold text-white hover:bg-blue-500 transition shadow-xs"
              >
                {currentStep < TOUR_STEPS.length - 1 ? (
                  <>
                    <span>Next</span>
                    <ChevronRight className="h-3.5 w-3.5" />
                  </>
                ) : (
                  <>
                    <Check className="h-3.5 w-3.5" />
                    <span>Done</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>,
    document.body
  )
}
