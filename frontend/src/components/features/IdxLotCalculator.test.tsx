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
    expect(screen.getByText(/Fraksi: Rp 25/i)).toBeInTheDocument()
  })

  it('updates total calculation when clicking quick lot buttons', () => {
    render(<IdxLotCalculator currentPrice={6000} ticker="BBCA.JK" />)
    const quickBtn = screen.getByRole('button', { name: /10 lot/i })
    fireEvent.click(quickBtn)
    expect(screen.getByText(/\(1,000 shares\)/)).toBeInTheDocument()
  })

  it('switches between Buy (0.15%) and Sell (0.25%) fees', () => {
    render(<IdxLotCalculator currentPrice={6000} ticker="BBCA.JK" />)
    const sellBtn = screen.getByRole('button', { name: /Sell \(0\.25%\)/i })
    fireEvent.click(sellBtn)
    expect(screen.getByText(/Estimated IDX Broker Fee \(0\.25%\)/i)).toBeInTheDocument()
  })
})
