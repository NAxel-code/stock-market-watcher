import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'

const push = vi.fn()
let nextParam: string | null = null

vi.mock('next/navigation', () => ({
  useRouter: () => ({ push }),
  useSearchParams: () => ({ get: (k: string) => (k === 'next' ? nextParam : null) }),
}))

vi.mock('@/lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/lib/api')>()
  return {
    ...actual,
    loginAccount: vi.fn(),
    loginAdminAccount: vi.fn(),
    registerAccount: vi.fn(),
    fetchCurrentUser: vi.fn(),
    fetchCloudWatchlist: vi.fn().mockResolvedValue({ owner_id: 'x', tickers: ['AAPL'], items: [] }),
    syncCloudWatchlist: vi.fn().mockResolvedValue({ owner_id: 'x', tickers: [], items: [] }),
  }
})

import { fetchCurrentUser, loginAccount, loginAdminAccount, registerAccount } from '@/lib/api'
import { useUIStore } from '@/stores/useUIStore'
import { LoginForm } from './LoginForm'

const adminRes = {
  access_token: 'tok-admin',
  token_type: 'bearer',
  user: { id: 'a1', email: 'admin@x.test', display_name: 'Admin', created_at: 'now', role: 'admin' as const },
}

function fill(email: string, password: string) {
  fireEvent.change(screen.getByLabelText('Email'), { target: { value: email } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: password } })
}

describe('LoginForm', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    nextParam = null
    useUIStore.setState({ user: null, language: 'en' })
  })

  it('user sign-in page does not advertise the admin login (A2)', () => {
    render(<LoginForm variant="user" />)
    for (const link of screen.queryAllByRole('link')) {
      expect(link.getAttribute('href')).not.toMatch(/admin|ops/)
    }
    expect(screen.queryByText(/admin/i)).toBeNull()
  })

  it('admin variant has no register tab and calls the admin endpoint', async () => {
    vi.mocked(loginAdminAccount).mockResolvedValue(adminRes)
    vi.mocked(fetchCurrentUser).mockResolvedValue(adminRes.user)
    render(<LoginForm variant="admin" />)
    expect(screen.queryByRole('tab', { name: 'Create account' })).toBeNull()

    fill('admin@x.test', 'correct-horse-battery')
    fireEvent.change(screen.getByLabelText('Authenticator code'), { target: { value: '123 456' } })
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() =>
      expect(loginAdminAccount).toHaveBeenCalledWith({ email: 'admin@x.test', password: 'correct-horse-battery', otp: '123456' })
    )
    expect(loginAccount).not.toHaveBeenCalled()
    await waitFor(() => expect(useUIStore.getState().user?.role).toBe('admin'))
    expect(fetchCurrentUser).toHaveBeenCalled() // S6: the role came from /auth/me
  })

  it('S6: a role in the login response alone does not make the session admin', async () => {
    vi.mocked(loginAccount).mockResolvedValue(adminRes)
    vi.mocked(fetchCurrentUser).mockResolvedValue({ ...adminRes.user, role: 'user' })
    render(<LoginForm variant="user" />)
    fill('admin@x.test', 'secret123')
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    await waitFor(() => expect(fetchCurrentUser).toHaveBeenCalled())
    await waitFor(() => expect(useUIStore.getState().user?.role).toBe('user'))
  })

  it('redirects to a safe next path and ignores external ones', async () => {
    vi.mocked(loginAccount).mockResolvedValue({ ...adminRes, user: { ...adminRes.user, role: 'user' } })
    nextParam = '//evil.com'
    render(<LoginForm variant="user" />)
    fill('u@x.test', 'secret123')
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    await waitFor(() => expect(push).toHaveBeenCalledWith('/'))
  })

  it('validates email and password length before calling the API', async () => {
    render(<LoginForm variant="user" />)
    fireEvent.click(screen.getByRole('tab', { name: 'Create account' }))
    fill('not-an-email', '123')
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('valid email')
    expect(registerAccount).not.toHaveBeenCalled()

    fill('u@x.test', '123')
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('at least 6')
    expect(registerAccount).not.toHaveBeenCalled()
  })

  it('admin variant requires a six-digit authenticator code (A2)', async () => {
    render(<LoginForm variant="admin" />)
    fill('admin@x.test', 'correct-horse-battery')
    fireEvent.change(screen.getByLabelText('Authenticator code'), { target: { value: '12345' } })
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('6-digit')
    expect(loginAdminAccount).not.toHaveBeenCalled()
  })

  it('user variant has no authenticator code field', () => {
    render(<LoginForm variant="user" />)
    expect(screen.queryByLabelText('Authenticator code')).toBeNull()
  })

  it('shows the API error when the admin login is refused', async () => {
    vi.mocked(loginAdminAccount).mockRejectedValue(new Error('This account does not have admin access'))
    render(<LoginForm variant="admin" />)
    fill('u@x.test', 'secret123')
    fireEvent.change(screen.getByLabelText('Authenticator code'), { target: { value: '123456' } })
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('admin access')
    expect(useUIStore.getState().user).toBeNull()
  })
})
