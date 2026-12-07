import type { Metadata } from 'next'
import { Suspense } from 'react'
import { LoginForm } from '@/components/features/LoginForm'

export const metadata: Metadata = { robots: { index: false, follow: false } }

export default function AdminLoginPage() {
  return (
    <Suspense>
      <LoginForm variant="admin" />
    </Suspense>
  )
}
