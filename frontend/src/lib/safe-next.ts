/** Return `next` only when it is a same-origin path (not a login page); otherwise `fallback`. */
export function safeNextPath(next: string | null | undefined, fallback: string): string {
  if (!next || !next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) return fallback
  if (next === '/login' || next.startsWith('/login?') || next.startsWith('/admin/login')) return fallback
  return next
}
