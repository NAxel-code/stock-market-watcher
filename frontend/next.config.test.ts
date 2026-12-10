import { describe, expect, it } from 'vitest'
import nextConfig from './next.config'

describe('security headers (SEC8)', () => {
  it('are sent on every page, and no other site may frame it', async () => {
    const [rule] = (await nextConfig.headers?.()) ?? []
    expect(rule?.source).toBe('/:path*')
    const headers = Object.fromEntries(rule.headers.map((h) => [h.key, h.value]))
    expect(headers['Content-Security-Policy']).toContain("frame-ancestors 'none'")
    expect(headers['X-Frame-Options']).toBe('DENY')
    expect(headers['X-Content-Type-Options']).toBe('nosniff')
    expect(headers['Referrer-Policy']).toBe('strict-origin-when-cross-origin')
  })
})
