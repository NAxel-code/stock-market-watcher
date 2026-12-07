import { describe, it, expect, beforeEach } from 'vitest'
import { WORKSPACE_ID_KEY, ensureClientWorkspaceId } from './api'

describe('ensureClientWorkspaceId (A3)', () => {
  beforeEach(() => window.localStorage.clear())

  it('creates a random UUID-based ID that matches the backend pattern and persists it', () => {
    const id = ensureClientWorkspaceId()
    expect(id).toMatch(/^ws-[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
    expect(id.length).toBeLessThanOrEqual(64)
    expect(window.localStorage.getItem(WORKSPACE_ID_KEY)).toBe(id)
    expect(ensureClientWorkspaceId()).toBe(id)
  })

  it('gives different visitors different IDs', () => {
    const first = ensureClientWorkspaceId()
    window.localStorage.clear()
    expect(ensureClientWorkspaceId()).not.toBe(first)
  })
})
