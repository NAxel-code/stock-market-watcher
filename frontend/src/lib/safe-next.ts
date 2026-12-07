/** Unlisted admin sign-in page (A2): not linked anywhere, kept out of search indexes. */
export const ADMIN_LOGIN_PATH = '/ops/sign-in'

/** Return `next` only when it is a same-origin path (not a login page); otherwise `fallback`. */
export function safeNextPath(next: string | null | undefined, fallback: string): string {
  if (!next || !next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) return fallback
  if (next === '/login' || next.startsWith('/login?') || next.startsWith(ADMIN_LOGIN_PATH)) return fallback
  return next
}
