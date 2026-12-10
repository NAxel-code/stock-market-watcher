/** Unlisted admin sign-in page (A2): not linked anywhere, kept out of search indexes. */
export const ADMIN_LOGIN_PATH = '/ops/sign-in'

/** Return `next` only when it is a same-origin path (not a login page); otherwise `fallback`. */
export function safeNextPath(next: string | null | undefined, fallback: string): string {
  if (!next || !next.startsWith('/')) return fallback
  // SEC7: judge the URL the browser would open, not the text: it drops tabs and newlines and reads \ as /,
  // so "/<tab>/evil.com" is another site.
  const base = 'http://same-origin.invalid'
  try {
    const url = new URL(next, base)
    if (url.origin !== base || url.pathname.startsWith('//')) return fallback
  } catch {
    return fallback
  }
  if (next === '/login' || next.startsWith('/login?') || next.startsWith(ADMIN_LOGIN_PATH)) return fallback
  return next
}
