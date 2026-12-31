// Pointy-top hexes in axial coordinates (q, r), measured in world pixels.

export const HEX_WIDTH = 128
// Matches the tile images (572 x 665 px of visible hex).
export const HEX_HEIGHT = (HEX_WIDTH * 665) / 572
export const ROW_HEIGHT = HEX_HEIGHT * 0.75

export interface Rect {
  left: number
  top: number
  right: number
  bottom: number
}

export function hexCenter(q: number, r: number) {
  return { x: HEX_WIDTH * (q + r / 2), y: ROW_HEIGHT * r }
}

/** Culling: calls `visit` only for hexes that can overlap `view`, row by row from the top. */
export function forEachVisibleHex(
  view: Rect,
  visit: (q: number, r: number) => void,
) {
  const firstRow = Math.ceil((view.top - HEX_HEIGHT / 2) / ROW_HEIGHT)
  const lastRow = Math.floor((view.bottom + HEX_HEIGHT / 2) / ROW_HEIGHT)

  for (let r = firstRow; r <= lastRow; r++) {
    const firstQ = Math.ceil((view.left - HEX_WIDTH / 2) / HEX_WIDTH - r / 2)
    const lastQ = Math.floor((view.right + HEX_WIDTH / 2) / HEX_WIDTH - r / 2)
    for (let q = firstQ; q <= lastQ; q++) visit(q, r)
  }
}

/** Adds the outline of a hex to the current path. */
export function traceHex(path: CanvasRenderingContext2D, q: number, r: number) {
  const { x, y } = hexCenter(q, r)

  path.moveTo(x, y - HEX_HEIGHT / 2)
  path.lineTo(x + HEX_WIDTH / 2, y - HEX_HEIGHT / 4)
  path.lineTo(x + HEX_WIDTH / 2, y + HEX_HEIGHT / 4)
  path.lineTo(x, y + HEX_HEIGHT / 2)
  path.lineTo(x - HEX_WIDTH / 2, y + HEX_HEIGHT / 4)
  path.lineTo(x - HEX_WIDTH / 2, y - HEX_HEIGHT / 4)
  path.closePath()
}

/** The hex containing a point given in world pixels. */
export function hexAt(x: number, y: number) {
  // Fractional axial coordinates, rounded in cube space (q + r + s = 0).
  const r = y / ROW_HEIGHT
  const q = x / HEX_WIDTH - r / 2
  const s = -q - r

  let roundedQ = Math.round(q)
  let roundedR = Math.round(r)
  const roundedS = Math.round(s)
  const dq = Math.abs(roundedQ - q)
  const dr = Math.abs(roundedR - r)
  const ds = Math.abs(roundedS - s)
  if (dq > dr && dq > ds) roundedQ = -roundedR - roundedS
  else if (dr > ds) roundedR = -roundedQ - roundedS

  return { q: roundedQ, r: roundedR }
}
