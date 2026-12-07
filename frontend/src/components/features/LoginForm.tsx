'use client'

import React, { useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { z } from 'zod'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { ensureClientWorkspaceId, loginAccount, loginAdminAccount, registerAccount } from '@/lib/api'
import { safeNextPath } from '@/lib/safe-next'
import { useUIStore } from '@/stores/useUIStore'
import { cn } from '@/lib/utils'

type Mode = 'login' | 'register'

const loginSchema = z.object({
  email: z.string().trim().email(),
  password: z.string().min(1),
})

const adminSchema = loginSchema.extend({
  otp: z.string().regex(/^\d{6}$/),
})

const registerSchema = loginSchema.extend({
  password: z.string().min(6),
  displayName: z.string().trim().max(80).optional(),
})

const COPY = {
  en: {
    userEyebrow: 'Account · watchlist, portfolio and alerts synced across devices',
    adminEyebrow: 'Restricted · admin accounts only',
    userTitle: 'Sign in to StockPulse',
    adminTitle: 'Admin sign in',
    login: 'Sign in',
    register: 'Create account',
    email: 'Email',
    password: 'Password',
    passwordHint: 'At least 6 characters',
    displayName: 'Display name (optional)',
    working: 'Please wait…',
    invalidEmail: 'Enter a valid email address.',
    shortPassword: 'Password must be at least 6 characters.',
    emptyPassword: 'Enter your password.',
    welcome: 'Signed in as',
    created: 'Account created for',
    toUser: 'Not an admin? Use the regular sign in',
    otp: 'Authenticator code',
    otpHint: '6-digit code from your authenticator app',
    invalidOtp: 'Enter the 6-digit code from your authenticator app.',
  },
  id: {
    userEyebrow: 'Akun · watchlist, portofolio, dan alert tersinkron di semua perangkat',
    adminEyebrow: 'Terbatas · khusus akun admin',
    userTitle: 'Masuk ke StockPulse',
    adminTitle: 'Masuk sebagai admin',
    login: 'Masuk',
    register: 'Daftar',
    email: 'Email',
    password: 'Kata sandi',
    passwordHint: 'Minimal 6 karakter',
    displayName: 'Nama tampilan (opsional)',
    working: 'Mohon tunggu…',
    invalidEmail: 'Masukkan alamat email yang valid.',
    shortPassword: 'Kata sandi minimal 6 karakter.',
    emptyPassword: 'Masukkan kata sandi.',
    welcome: 'Masuk sebagai',
    created: 'Akun dibuat untuk',
    toUser: 'Bukan admin? Pakai halaman masuk biasa',
    otp: 'Kode autentikator',
    otpHint: 'Kode 6 digit dari aplikasi autentikator',
    invalidOtp: 'Masukkan kode 6 digit dari aplikasi autentikator.',
  },
} as const

export function LoginForm({ variant }: { variant: 'user' | 'admin' }) {
  const router = useRouter()
  const searchParams = useSearchParams()
  const { setAuthSession, language } = useUIStore()
  const t = COPY[language] ?? COPY.en
  const isAdmin = variant === 'admin'

  const [mode, setMode] = useState<Mode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [otp, setOtp] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const isRegister = !isAdmin && mode === 'register'

  const cleanOtp = otp.replace(/\s/g, '')

  const validate = (): string | null => {
    const schema = isAdmin ? adminSchema : isRegister ? registerSchema : loginSchema
    const parsed = schema.safeParse({
      email,
      password,
      displayName: displayName || undefined,
      otp: cleanOtp,
    })
    if (parsed.success) return null
    const field = parsed.error.issues[0]?.path[0]
    if (field === 'email') return t.invalidEmail
    if (field === 'otp') return t.invalidOtp
    if (field === 'password') return isRegister ? t.shortPassword : t.emptyPassword
    return parsed.error.issues[0]?.message ?? null
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    const problem = validate()
    setError(problem)
    if (problem) return

    setLoading(true)
    try {
      const workspaceId = ensureClientWorkspaceId()
      const res = isAdmin
        ? await loginAdminAccount({ email: email.trim(), password, otp: cleanOtp })
        : isRegister
        ? await registerAccount({
            email: email.trim(),
            password,
            display_name: displayName.trim() || undefined,
            workspace_id: workspaceId,
          })
        : await loginAccount({ email: email.trim(), password, workspace_id: workspaceId })

      await setAuthSession(res.access_token, {
        id: res.user.id,
        email: res.user.email,
        display_name: res.user.display_name,
        role: res.user.role ?? 'user',
      })
      toast.success(`${isRegister ? t.created : t.welcome} ${res.user.email}`)
      router.push(safeNextPath(searchParams.get('next'), '/'))
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Authentication failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto w-full max-w-sm pt-10 sm:pt-16">
      <div className="text-xs text-[#71717a]">{isAdmin ? t.adminEyebrow : t.userEyebrow}</div>
      <h1 className="mt-1 text-2xl font-semibold tracking-tight text-[#f4f4f5]">
        {isAdmin ? t.adminTitle : t.userTitle}
      </h1>

      {!isAdmin && (
        <div role="tablist" className="mt-6 inline-flex rounded-lg border border-[#222226] p-0.5 text-sm">
          {(['login', 'register'] as const).map((m) => (
            <button
              key={m}
              type="button"
              role="tab"
              aria-selected={mode === m}
              onClick={() => {
                setMode(m)
                setError(null)
              }}
              className={cn(
                'rounded-md px-3 py-1 font-medium transition-colors',
                mode === m ? 'bg-[#f4f4f5] text-[#09090b]' : 'text-[#a1a1aa] hover:text-[#f4f4f5]'
              )}
            >
              {m === 'login' ? t.login : t.register}
            </button>
          ))}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
        {isRegister && (
          <label className="block text-sm">
            <span className="text-[#a1a1aa]">{t.displayName}</span>
            <Input
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              autoComplete="nickname"
              className="mt-1 h-9 border-[#222226] bg-[#0f0f12]"
            />
          </label>
        )}
        <label className="block text-sm">
          <span className="text-[#a1a1aa]">{t.email}</span>
          <Input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            className="mt-1 h-9 border-[#222226] bg-[#0f0f12]"
          />
        </label>
        <div>
          <label className="block text-sm">
            <span className="text-[#a1a1aa]">{t.password}</span>
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete={isRegister ? 'new-password' : 'current-password'}
              className="mt-1 h-9 border-[#222226] bg-[#0f0f12]"
            />
          </label>
          {isRegister && <p className="mt-1 text-xs text-[#71717a]">{t.passwordHint}</p>}
        </div>
        {isAdmin && (
          <div>
            <label className="block text-sm">
              <span className="text-[#a1a1aa]">{t.otp}</span>
              <Input
                value={otp}
                onChange={(e) => setOtp(e.target.value)}
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={9}
                className="mt-1 h-9 border-[#222226] bg-[#0f0f12] font-mono tracking-widest"
              />
            </label>
            <p className="mt-1 text-xs text-[#71717a]">{t.otpHint}</p>
          </div>
        )}

        {error && (
          <p role="alert" className="text-sm text-[#ff3b56]">
            {error}
          </p>
        )}

        <Button
          type="submit"
          disabled={loading}
          className="h-9 w-full bg-[#f4f4f5] font-semibold text-[#09090b] hover:bg-white"
        >
          {loading ? t.working : isRegister ? t.register : t.login}
        </Button>
      </form>

      {isAdmin && (
        <Link
          href="/login"
          className="mt-6 inline-block text-xs text-[#71717a] underline-offset-4 hover:text-[#f4f4f5] hover:underline"
        >
          {t.toUser}
        </Link>
      )}
    </div>
  )
}
