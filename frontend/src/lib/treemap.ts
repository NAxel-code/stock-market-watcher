/** One tile of a treemap: position and size as fractions (0..1) of the box. */
export interface TreemapTile<T> {
  item: T
  x: number
  y: number
  w: number
  h: number
}

interface Cell<T> {
  item: T
  area: number
}

/** Worst aspect ratio of a row of areas laid along a side of length `side` (Bruls, Huizing & van Wijk). */
function worst(areas: number[], side: number): number {
  const sum = areas.reduce((a, b) => a + b, 0)
  const max = Math.max(...areas)
  const min = Math.min(...areas)
  return Math.max((side * side * max) / (sum * sum), (sum * sum) / (side * side * min))
}

/**
 * P7: squarified treemap. Each item's tile area is proportional to `value(item)`; items without a positive
 * value get no tile (the caller shows them elsewhere rather than sizing them by a guess). `aspect` is the
 * box's width / height, so tiles come out near square in the box as drawn.
 */
export function squarify<T>(items: readonly T[], value: (item: T) => number, aspect = 1): TreemapTile<T>[] {
  const valued = items
    .map((item) => ({ item, v: value(item) }))
    .filter((c) => Number.isFinite(c.v) && c.v > 0)
    .sort((a, b) => b.v - a.v)
  const total = valued.reduce((a, c) => a + c.v, 0)
  if (total <= 0) return []

  const width = aspect
  const height = 1
  const cells: Cell<T>[] = valued.map((c) => ({ item: c.item, area: (c.v / total) * width * height }))
  const out: TreemapTile<T>[] = []
  const rect = { x: 0, y: 0, w: width, h: height }

  const place = (row: Cell<T>[]) => {
    const sum = row.reduce((a, c) => a + c.area, 0)
    if (rect.w >= rect.h) {
      // A column on the left, as wide as the row's area needs.
      const colW = sum / rect.h
      let y = rect.y
      for (const c of row) {
        const h = c.area / colW
        out.push({ item: c.item, x: rect.x, y, w: colW, h })
        y += h
      }
      rect.x += colW
      rect.w -= colW
    } else {
      // A row along the top.
      const rowH = sum / rect.w
      let x = rect.x
      for (const c of row) {
        const w = c.area / rowH
        out.push({ item: c.item, x, y: rect.y, w, h: rowH })
        x += w
      }
      rect.y += rowH
      rect.h -= rowH
    }
  }

  let row: Cell<T>[] = []
  for (const cell of cells) {
    const side = Math.min(rect.w, rect.h)
    const areas = row.map((c) => c.area)
    if (row.length === 0 || worst([...areas, cell.area], side) <= worst(areas, side)) {
      row.push(cell)
    } else {
      place(row)
      row = [cell]
    }
  }
  if (row.length > 0) place(row)

  return out.map((t) => ({ ...t, x: t.x / width, w: t.w / width }))
}
