import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { toast } from 'sonner'
import { AccountMenu } from './AccountMenu'
import { AUTH_TOKEN_KEY, logoutAccount } from '@/lib/api'
import { useUIStore } from '@/stores/useUIStore'

vi.mock('next/navigation', () => ({ usePathname: () => '/global/overview', useRouter: () => ({ refresh: vi.fn() }) }))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), warning: vi.fn() } }))
vi.mock('@/lib/api', async (original) => ({
  ...(await original<typeof import('@/lib/api')>()),
  logoutAccount: vi.fn(),
}))

describe('AccountMenu sign out (SEC4)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    window.localStorage.setItem(AUTH_TOKEN_KEY, 'token')
    useUIStore.setState({ user: { id: 'u1', email: 'user@example.com' }, language: 'en' })
  })

  const signOut = () => {
    render(<AccountMenu />)
    fireEvent.click(screen.getByRole('button', { name: 'Account' }))
    fireEvent.click(screen.getByText('Sign out'))
  }

  it('ends the session on the server while the token is still there to send', async () => {
    let tokenAtCall: string | null = null
    vi.mocked(logoutAccount).mockImplementation(async () => {
      tokenAtCall = window.localStorage.getItem(AUTH_TOKEN_KEY)
      return { status: 'signed_out' }
    })
    signOut()
    await waitFor(() => expect(toast.success).toHaveBeenCalled())
    expect(tokenAtCall).toBe('token')
    expect(window.localStorage.getItem(AUTH_TOKEN_KEY)).toBeNull()
    expect(useUIStore.getState().user).toBeNull()
  })

  it('still signs out here, and says so, when the server does not answer', async () => {
    vi.mocked(logoutAccount).mockRejectedValue(new Error('offline'))
    signOut()
    await waitFor(() => expect(toast.warning).toHaveBeenCalled())
    expect(window.localStorage.getItem(AUTH_TOKEN_KEY)).toBeNull()
    expect(useUIStore.getState().user).toBeNull()
  })
})
