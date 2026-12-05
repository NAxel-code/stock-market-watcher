import { Suspense } from 'react'
import { LoginForm } from '@/components/features/LoginForm'

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm variant="user" />
    </Suspense>
  )
}
