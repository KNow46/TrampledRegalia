import { apiFetch } from '@/services/api'

export interface MapArmy {
  id: number
  own: boolean
  owner_id: number
  /** Nickname. */
  owner: string
  /** Number of units. */
  size: number
  /** Empty for other players' armies. */
  units: Record<string, number>
  territory_id: number
  /** Set while marching, and when stopped between two hexes. */
  next_territory_id: number | null
  /** From territory_id to next_territory_id, 0 to 1. */
  progress: number
  /** Seconds to next_territory_id; null unless marching. */
  arrives_in: number | null
  /** Territory ids after next_territory_id. */
  path: number[]
  seconds_per_hex: number
  /** In a battle; takes no orders. */
  fighting: boolean
  /** On this device's clock; set when received. */
  received_at: number
}

async function armies(
  worldId: number,
  path: string,
  token: string | null,
  options: { method?: string; body?: unknown } = {},
): Promise<MapArmy[]> {
  const result = await apiFetch<{ armies: MapArmy[] }>(
    `/worlds/${worldId}/armies${path}`,
    { ...options, token },
  )
  const received_at = Date.now()
  return result.armies.map((army) => ({ ...army, received_at }))
}

export const fetchArmies = (worldId: number, token: string | null) =>
  armies(worldId, '', token)

export const moveArmy = (
  worldId: number,
  armyId: number,
  territoryId: number,
  token: string | null,
) =>
  armies(worldId, `/${armyId}/move`, token, {
    method: 'POST',
    body: { territory_id: territoryId },
  })

export const stopArmy = (
  worldId: number,
  armyId: number,
  token: string | null,
) => armies(worldId, `/${armyId}/stop`, token, { method: 'POST' })

export const splitArmy = (
  worldId: number,
  armyId: number,
  units: Record<string, number>,
  token: string | null,
) =>
  armies(worldId, `/${armyId}/split`, token, {
    method: 'POST',
    body: { units },
  })

export const mergeArmies = (
  worldId: number,
  armyId: number,
  token: string | null,
) => armies(worldId, `/${armyId}/merge`, token, { method: 'POST' })
