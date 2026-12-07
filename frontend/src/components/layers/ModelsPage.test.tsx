import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const fetchModelsOverview = vi.fn()
vi.mock('@/lib/api', () => ({ fetchModelsOverview: (...args: unknown[]) => fetchModelsOverview(...args) }))

import { useUIStore } from '@/stores/useUIStore'
import { ModelsPage } from './ModelsPage'

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <ModelsPage layer="global" />
    </QueryClientProvider>
  )
}

describe('ModelsPage access (A1)', () => {
  beforeEach(() => {
    fetchModelsOverview.mockReset()
    fetchModelsOverview.mockResolvedValue({ trend_signals: [], stress_tests: [], exposures: [] })
    useUIStore.setState({ user: null, displayCurrency: 'NATIVE', language: 'en' })
  })

  it.each([
    ['guest', null],
    ['user', { id: 'u1', email: 'u@x.test', role: 'user' as const }],
  ])('shows a restricted notice and does not call the API for %s', (_label, user) => {
    useUIStore.setState({ user })
    renderPage()
    expect(screen.getByText(/restricted to the Group/i)).toBeInTheDocument()
    expect(fetchModelsOverview).not.toHaveBeenCalled()
  })

  it('loads models for an admin', () => {
    useUIStore.setState({ user: { id: 'a1', email: 'a@x.test', role: 'admin' } })
    renderPage()
    expect(screen.queryByText(/restricted to the Group/i)).toBeNull()
    expect(fetchModelsOverview).toHaveBeenCalled()
  })
})
