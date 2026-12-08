import { describe, expect, it } from 'vitest'
import { squarify } from './treemap'

const caps = [3700, 3300, 1200, 900, 400, 250, 120, 60, 30]

describe('squarify', () => {
  it('gives each tile an area proportional to its value', () => {
    const tiles = squarify(caps, (v) => v, 2)
    const total = caps.reduce((a, b) => a + b, 0)
    expect(tiles).toHaveLength(caps.length)
    for (const t of tiles) expect(t.w * t.h).toBeCloseTo(t.item / total, 9)
  })

  it('fills the box without overlaps or overflow', () => {
    const tiles = squarify(caps, (v) => v, 2)
    expect(tiles.reduce((a, t) => a + t.w * t.h, 0)).toBeCloseTo(1, 9)
    for (const t of tiles) {
      expect(t.x).toBeGreaterThanOrEqual(-1e-9)
      expect(t.y).toBeGreaterThanOrEqual(-1e-9)
      expect(t.x + t.w).toBeLessThanOrEqual(1 + 1e-9)
      expect(t.y + t.h).toBeLessThanOrEqual(1 + 1e-9)
    }
    for (let i = 0; i < tiles.length; i++) {
      for (let j = i + 1; j < tiles.length; j++) {
        const a = tiles[i]
        const b = tiles[j]
        const ox = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)
        const oy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y)
        expect(ox <= 1e-9 || oy <= 1e-9).toBe(true)
      }
    }
  })

  it('puts the biggest value first and keeps tiles close to square', () => {
    const tiles = squarify([1, 1, 1, 1], (v) => v, 1)
    for (const t of tiles) expect(t.w).toBeCloseTo(t.h, 9)
    expect(squarify([5, 50, 20], (v) => v)[0].item).toBe(50)
  })

  it('leaves out items without a positive value and handles an empty list', () => {
    expect(squarify([10, 0, -3, Number.NaN], (v) => v).map((t) => t.item)).toEqual([10])
    expect(squarify([], (v: number) => v)).toEqual([])
  })
})
