import React from 'react'
import '@testing-library/jest-dom/vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { IdxLotCalculator } from './IdxLotCalculator'

describe('IdxLotCalculator component', () => {
  it('renders lot calculation with default 1 lot (100 shares)', () => {
    render(<IdxLotCalculator currentPrice={6000} ticker="BBCA.JK" />)
    expect(screen.getByText(/IDX Lot Calculator/)).toBeInTheDocument()
    expect(screen.getByText(/\(100 shares\)/)).toBeInTheDocument()
  })

  it('updates total calculation when clicking quick lot buttons', () => {
    render(<IdxLotCalculator currentPrice={6000} ticker="BBCA.JK" />)
    const quickBtn = screen.getByRole('button', { name: /10 lot/i })
    fireEvent.click(quickBtn)
    expect(screen.getByText(/\(1,000 shares\)/)).toBeInTheDocument()
  })

  it('toggles estimated price impact simulator and handles missing volume', () => {
    render(<IdxLotCalculator currentPrice={6000} ticker="BBCA.JK" volume={50_000_000} />)

    const toggleBtn = screen.getByRole('button', { name: /Estimated Price Impact/i })
    expect(toggleBtn).toBeInTheDocument()

    fireEvent.click(toggleBtn)

    expect(screen.getAllByText(/Estimated Price Impact/i).length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText(/Optimal Liquidity/i)).toBeInTheDocument()
    expect(screen.getByText(/Execution Urgency:/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Balanced \(Optimal\)/i })).toBeInTheDocument()

    const aggressiveBtn = screen.getByRole('button', { name: /Aggressive \(Swift\)/i })
    fireEvent.click(aggressiveBtn)
    expect(aggressiveBtn).toHaveClass('bg-blue-600')
  })

  it('shows Volume Unavailable instead of fabricating ADV when volume is missing', () => {
    render(<IdxLotCalculator currentPrice={6000} ticker="BBCA.JK" />)
    const toggleBtn = screen.getByRole('button', { name: /Estimated Price Impact/i })
    fireEvent.click(toggleBtn)
    expect(screen.getByText(/Volume Unavailable/i)).toBeInTheDocument()
  })
})
