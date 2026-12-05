import { describe, it, expect } from 'vitest'
import { safeNextPath } from './safe-next'

describe('safeNextPath', () => {
  it('accepts internal paths', () => {
    expect(safeNextPath('/idx/news', '/')).toBe('/idx/news')
    expect(safeNextPath('/stocks/BBCA.JK?tab=chart', '/')).toBe('/stocks/BBCA.JK?tab=chart')
  })

  it.each([null, undefined, '', 'idx/news', '//evil.com', '/\\evil.com', 'https://evil.com', 'javascript:alert(1)'])(
    'falls back for unsafe value %s',
    (value) => {
      expect(safeNextPath(value, '/global/overview')).toBe('/global/overview')
    }
  )

  it('does not bounce back to the login pages', () => {
    expect(safeNextPath('/login', '/')).toBe('/')
    expect(safeNextPath('/admin/login?next=/x', '/')).toBe('/')
  })
})
