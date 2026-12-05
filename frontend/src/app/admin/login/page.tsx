import { Suspense } from 'react'
import { LoginForm } from '@/components/features/LoginForm'

export default function AdminLoginPage() {
  return (
    <Suspense>
      <LoginForm variant="admin" />
    </Suspense>
  )
}
