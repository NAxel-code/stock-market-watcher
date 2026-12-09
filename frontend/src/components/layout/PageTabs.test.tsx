import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'

let pathname = '/global/overview'
vi.mock('next/navigation', () => ({ usePathname: () => pathname }))

import { useUIStore } from '@/stores/useUIStore'
import { PageTabs } from './PageTabs'

const admin = { role: 'admin' } as never

describe('PageTabs (P9: Models is Group-only)', () => {
  beforeEach(() => useUIStore.setState({ language: 'en', user: admin }))

  it('offers Models to an admin on Global', () => {
    pathname = '/global/overview'
    render(<PageTabs />)
    expect(screen.getByRole('link', { name: 'Models' })).toHaveAttribute('href', '/global/models')
  })

  it('does not offer Models on a market tab', () => {
    pathname = '/sgx/overview'
    render(<PageTabs />)
    expect(screen.queryByRole('link', { name: 'Models' })).toBeNull()
    expect(screen.getByRole('link', { name: 'Portfolio' })).toHaveAttribute('href', '/sgx/portfolio')
  })

  it('does not offer Models to someone outside the Group', () => {
    pathname = '/global/overview'
    useUIStore.setState({ user: null })
    render(<PageTabs />)
    expect(screen.queryByRole('link', { name: 'Models' })).toBeNull()
  })
})
