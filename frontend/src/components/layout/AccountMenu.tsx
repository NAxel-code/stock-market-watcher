'use client'

import { useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { usePathname, useRouter } from 'next/navigation'
import { ChevronDown, HelpCircle, LogOut, Moon, Sun } from 'lucide-react'
import { useTheme } from 'next-themes'
import { toast } from 'sonner'
import { logoutAccount } from '@/lib/api'
import { getTranslation } from '@/lib/i18n'
import { ADMIN_LOGIN_PATH } from '@/lib/safe-next'
import type { DisplayCurrency } from '@/lib/currency'
import { selectIsAdmin, useUIStore } from '@/stores/useUIStore'
import { cn } from '@/lib/utils'

const CURRENCIES: { value: DisplayCurrency; label: string }[] = [
  { value: 'NATIVE', label: 'Native' },
  { value: 'USD', label: 'USD' },
  { value: 'SGD', label: 'SGD' },
  { value: 'IDR', label: 'IDR' },
]

function Segmented<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T
  options: { value: T; label: string }[]
  onChange: (v: T) => void
  label: string
}) {
  return (
    <div role="group" aria-label={label} className="flex rounded-md border border-[#222226] p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            'flex-1 rounded px-2 py-1 font-mono text-[11px] font-semibold transition-colors',
            value === o.value ? 'bg-[#f4f4f5] text-[#09090b]' : 'text-[#a1a1aa] hover:text-[#f4f4f5]'
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}

/** Sign-in entry for guests; account, preferences and sign-out for everyone in one menu. */
export function AccountMenu() {
  const pathname = usePathname() ?? '/'
  // The menu remembers the path it was opened on, so navigating closes it.
  const [openedOn, setOpenedOn] = useState<string | null>(null)
  const open = openedOn === pathname
  const setOpen = (next: boolean | ((v: boolean) => boolean)) =>
    setOpenedOn((typeof next === 'function' ? next(open) : next) ? pathname : null)
  const ref = useRef<HTMLDivElement>(null)
  const router = useRouter()
  const { theme, setTheme } = useTheme()
  const { user, language, setLanguage, displayCurrency, setDisplayCurrency, setAuthSession, openTutorial } =
    useUIStore()
  const isAdmin = useUIStore(selectIsAdmin)
  const t = (k: Parameters<typeof getTranslation>[0]) => getTranslation(k, language)

  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpenedOn(null)
    }
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpenedOn(null)
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const next = pathname.startsWith('/login') || pathname.startsWith(ADMIN_LOGIN_PATH) ? '' : `?next=${encodeURIComponent(pathname)}`

  const signOut = async () => {
    const endedOnServer = await logoutAccount().then(() => true, () => false)
    await setAuthSession(null, null)
    setOpen(false)
    if (endedOnServer) {
      toast.success(language === 'id' ? 'Berhasil keluar.' : 'Signed out.')
    } else {
      toast.warning(
        language === 'id'
          ? 'Keluar di browser ini. Server tidak mengonfirmasi akhir sesi.'
          : 'Signed out in this browser. The server did not confirm the end of the session.'
      )
    }
    router.refresh()
  }

  return (
    <div ref={ref} className="relative flex shrink-0 items-center gap-1">
      {!user && (
        <Link
          href={`/login${next}`}
          className="rounded-md bg-[#f4f4f5] px-3 py-1 text-[13px] font-semibold text-[#09090b] hover:bg-white"
        >
          {t('signIn')}
        </Link>
      )}
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={t('account')}
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1.5 rounded-md border border-transparent px-1.5 py-1 text-[13px] text-[#a1a1aa] hover:border-[#222226] hover:text-[#f4f4f5]"
      >
        {user && (
          <span className="max-w-[110px] truncate text-[#e4e4e7]">{user.display_name || user.email}</span>
        )}
        {isAdmin && (
          <span className="rounded border border-[#3f3f46] px-1 font-mono text-[10px] font-semibold text-[#e4e4e7]">
            ADMIN
          </span>
        )}
        <ChevronDown className="h-3.5 w-3.5" />
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 top-full z-50 mt-2 w-64 space-y-3 rounded-lg border border-[#222226] bg-[#0f0f12] p-3 shadow-2xl"
        >
          {user ? (
            <div className="border-b border-[#222226] pb-3">
              <div className="truncate text-sm text-[#f4f4f5]">{user.display_name || user.email}</div>
              <div className="truncate text-xs text-[#71717a]">{user.email}</div>
            </div>
          ) : (
            <div className="flex gap-2 border-b border-[#222226] pb-3 text-xs">
              <Link href={`/login${next}`} className="text-[#f4f4f5] hover:underline">
                {t('signIn')}
              </Link>
            </div>
          )}

          <div className="space-y-1.5">
            <div className="text-[11px] text-[#71717a]">{t('totalsCurrency')}</div>
            <Segmented
              label={t('totalsCurrency')}
              value={displayCurrency}
              options={CURRENCIES}
              onChange={setDisplayCurrency}
            />
          </div>

          <div className="space-y-1.5">
            <div className="text-[11px] text-[#71717a]">{t('languageLabel')}</div>
            <Segmented
              label={t('languageLabel')}
              value={language}
              options={[
                { value: 'en', label: 'EN' },
                { value: 'id', label: 'ID' },
              ]}
              onChange={setLanguage}
            />
          </div>

          <div className="flex items-center justify-between gap-2 border-t border-[#222226] pt-3 text-xs">
            <button
              type="button"
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
              className="flex items-center gap-1.5 text-[#a1a1aa] hover:text-[#f4f4f5]"
            >
              {theme === 'dark' ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              {t('themeLabel')}
            </button>
            <button
              type="button"
              onClick={() => {
                setOpen(false)
                openTutorial()
              }}
              className="flex items-center gap-1.5 text-[#a1a1aa] hover:text-[#f4f4f5]"
            >
              <HelpCircle className="h-3.5 w-3.5" />
              {t('guide')}
            </button>
            {user && (
              <button
                type="button"
                onClick={signOut}
                className="flex items-center gap-1.5 text-[#a1a1aa] hover:text-[#ff3b56]"
              >
                <LogOut className="h-3.5 w-3.5" />
                {t('signOut')}
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
