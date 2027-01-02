// Borders and names of the kingdoms.
import { HEX_HEIGHT, HEX_WIDTH, hexCenter } from '@/map/hex'
import type { Territory } from '@/services/worlds'

// Corners as parts of the hex size from its centre, clockwise from the top.
const CORNERS = [
  [0, -0.5],
  [0.5, -0.25],
  [0.5, 0.25],
  [0, 0.5],
  [-0.5, 0.25],
  [-0.5, -0.25],
] as const
// The neighbour (q, r) behind the edge from CORNERS[i] to the next one.
const NEIGHBOURS = [
  [1, -1],
  [1, 0],
  [0, 1],
  [-1, 1],
  [-1, 0],
  [0, -1],
] as const
// Drawn a bit inside the hex, so that the lines of two kingdoms show side by side.
const INSET = 0.955
const WIDTH = 3.5

type TileAt = (q: number, r: number) => Territory | undefined

/** The edges of an owned tile behind which its owner's land ends. */
export function drawBorder(
  context: CanvasRenderingContext2D,
  tile: Territory,
  tileAt: TileAt,
  color: string,
) {
  const { x, y } = hexCenter(tile.q, tile.r)
  const corner = (index: number) => {
    const [dx, dy] = CORNERS[index % CORNERS.length]!
    return [x + dx * HEX_WIDTH * INSET, y + dy * HEX_HEIGHT * INSET] as const
  }

  context.beginPath()
  NEIGHBOURS.forEach(([dq, dr], edge) => {
    if (tileAt(tile.q + dq, tile.r + dr)?.owner_id === tile.owner_id) return
    context.moveTo(...corner(edge))
    context.lineTo(...corner(edge + 1))
  })
  context.lineCap = 'round'
  // Dark underneath, to stand out from the ground.
  context.lineWidth = WIDTH + 2
  context.strokeStyle = 'rgba(20, 14, 8, 0.7)'
  context.stroke()
  context.lineWidth = WIDTH
  context.strokeStyle = `rgb(${color})`
  context.stroke()
  context.lineCap = 'butt'
}

export interface Kingdom {
  ownerId: number
  /** Where its name goes: its tile closest to its middle. */
  tile: Territory
}

/** Every connected piece of land of one owner. */
export function findKingdoms(
  territories: Iterable<Territory>,
  tileAt: TileAt,
): Kingdom[] {
  const kingdoms: Kingdom[] = []
  const seen = new Set<Territory>()
  for (const start of territories) {
    const ownerId = start.owner_id
    if (ownerId === null || seen.has(start)) continue
    const land = [start]
    seen.add(start)
    // Grows while it is walked through.
    for (const tile of land) {
      for (const [dq, dr] of NEIGHBOURS) {
        const next = tileAt(tile.q + dq, tile.r + dr)
        if (next?.owner_id !== ownerId || seen.has(next)) continue
        seen.add(next)
        land.push(next)
      }
    }

    const centers = land.map((tile) => hexCenter(tile.q, tile.r))
    const middle = {
      x: centers.reduce((sum, { x }) => sum + x, 0) / land.length,
      y: centers.reduce((sum, { y }) => sum + y, 0) / land.length,
    }
    const distances = centers.map(({ x, y }) =>
      Math.hypot(x - middle.x, y - middle.y),
    )
    const closest = distances.indexOf(Math.min(...distances))
    kingdoms.push({ ownerId, tile: land[closest]! })
  }
  return kingdoms
}
