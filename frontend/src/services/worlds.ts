import { apiFetch } from '@/services/api'

export interface WorldSummary {
  id: number
  nickname: string
}

/** A field building being built or upgraded. */
export interface Construction {
  building_type: string
  duration_seconds: number
  remaining_seconds: number
  /** On this device's clock; set when received. */
  finishes_at?: number
}

export interface Territory {
  id: number
  q: number
  r: number
  owner_id: number | null
  has_castle: boolean
  terrain: string
  /** The building in the field, once it is built. */
  building_type: string | null
  /** Only on the player's own territories. */
  construction: Construction | null
}

export interface WorldMap {
  player_id: number
  /** Nicknames by player id. */
  players: Record<number, string>
  territories: Territory[]
}

export interface CastleBuilding {
  building_type: string
  /** 0 = not built. */
  level: number
  max_level: number
  /** Per hour, now and at the next level; null if it produces nothing. */
  production: {
    resource: (typeof RESOURCES)[number]
    per_hour: number
    next_per_hour: number | null
  } | null
  /** Only for the barracks: how much faster units are recruited, in percent. */
  training_speed: { percent: number; next_percent: number | null } | null
  /** The next level; null at the maximum one. */
  upgrade: {
    cost: Partial<Record<(typeof RESOURCES)[number], number>>
    duration_seconds: number
    /** null until it is started. */
    remaining_seconds: number | null
  } | null
}

export interface Castle {
  buildings: CastleBuilding[]
}

export const RESOURCES = ['wood', 'stone', 'food', 'iron', 'gold'] as const

export type Resources = Record<
  (typeof RESOURCES)[number],
  /** per_hour of food is negative when the army eats more than is produced. */
  { amount: number; per_hour: number }
> & {
  /** Percent of fighting power lost by every unit. */
  hunger: number
}

export const fetchResources = (worldId: number, token: string | null) =>
  apiFetch<Resources>(`/worlds/${worldId}/resources`, { token })

export const fetchCastle = (
  worldId: number,
  territoryId: number,
  token: string | null,
) => apiFetch<Castle>(`/worlds/${worldId}/castles/${territoryId}`, { token })

export const startUpgrade = (
  worldId: number,
  territoryId: number,
  buildingType: string,
  token: string | null,
) =>
  apiFetch<Castle>(
    `/worlds/${worldId}/castles/${territoryId}/buildings/${buildingType}/upgrade`,
    { method: 'POST', token },
  )

/** The field building of a territory, or everything that can be built there. */
export const fetchTerritory = (
  worldId: number,
  territoryId: number,
  token: string | null,
) =>
  apiFetch<Castle>(`/worlds/${worldId}/territories/${territoryId}`, { token })

export const startFieldUpgrade = (
  worldId: number,
  territoryId: number,
  buildingType: string,
  token: string | null,
) =>
  apiFetch<Castle>(
    `/worlds/${worldId}/territories/${territoryId}/buildings/${buildingType}/upgrade`,
    { method: 'POST', token },
  )

export const fetchWorlds = (token: string | null) =>
  apiFetch<WorldSummary[]>('/worlds', { token })

export const fetchWorldMap = (worldId: number, token: string | null) =>
  apiFetch<WorldMap>(`/worlds/${worldId}/map`, { token })
