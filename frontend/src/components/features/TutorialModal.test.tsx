import React from 'react'
import '@testing-library/jest-dom/vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { TutorialModal } from './TutorialModal'
import { useInstrumentStore } from '@/lib/instruments'
import type { Instrument } from '@/types/stock'

const inst = (ticker: string, market: Instrument['market'], sector: string): Instrument => ({
  ticker, name: `${ticker} name`, market, currency: 'X', type: 'stock', lot_size: 1, tick_rule: null, sector, isin: null, cik: null,
})

// Mock next/navigation
vi.mock('next/navigation', () => ({
  useRouter: () => ({
    push: vi.fn(),
  }),
}))

describe('TutorialModal component', () => {
  it('does not render when isOpen is false', () => {
    const { container } = render(<TutorialModal isOpen={false} onClose={vi.fn()} />)
    expect(container.firstChild).toBeNull()
  })

  it('renders title and first step when isOpen is true', () => {
    render(<TutorialModal isOpen={true} onClose={vi.fn()} />)
    expect(screen.getByText(/TetraHedge Platform Guide/i)).toBeInTheDocument()
    expect(screen.getByText(/Instant ticker lookup/i)).toBeInTheDocument()
  })

  it('navigates through steps when clicking Next', () => {
    render(<TutorialModal isOpen={true} onClose={vi.fn()} />)
    const nextBtn = screen.getByRole('button', { name: /Next/i })
    fireEvent.click(nextBtn)
    expect(screen.getByText(/Trading status for the US, Singapore/i)).toBeInTheDocument()
  })

  it('switches to Popular Tickers Cheat Sheet tab and displays stock list', () => {
    useInstrumentStore.setState({
      byTicker: Object.fromEntries(
        [inst('BBCA.JK', 'IDX', 'Financials'), inst('D05.SI', 'SGX', 'Financials'), inst('NVDA', 'US', 'Technology')]
          .map((i) => [i.ticker, i])
      ),
    })
    render(<TutorialModal isOpen={true} onClose={vi.fn()} />)
    const cheatSheetTab = screen.getByRole('button', { name: /Popular Tickers Cheat Sheet/i })
    fireEvent.click(cheatSheetTab)
    expect(screen.getByText('BBCA.JK')).toBeInTheDocument()
    expect(screen.getByText('NVDA')).toBeInTheDocument()
    expect(screen.getByText('D05.SI')).toBeInTheDocument() // S4: Singapore names come with the registry
  })

  it('calls onClose when close button is clicked', () => {
    const handleClose = vi.fn()
    render(<TutorialModal isOpen={true} onClose={handleClose} />)
    const closeBtn = screen.getByRole('button', { name: /Close guide/i })
    fireEvent.click(closeBtn)
    expect(handleClose).toHaveBeenCalledTimes(1)
  })
})
