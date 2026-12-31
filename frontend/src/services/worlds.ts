import { apiFetch } from '@/services/api'

export interface WorldSummary {
  id: number
  nickname: string
}

export interface Territory {
  id: number
  q: number
  r: number
  owner_id: number | null
  has_castle: boolean
}

export interface WorldMap {
  player_id: number
  territories: Territory[]
}

export interface Castle {
  buildings: { building_type: string; level: number }[]
}

export const RESOURCES = ['wood', 'stone', 'food', 'iron', 'gold'] as const

export type Resources = Record<
  (typeof RESOURCES)[number],
  { amount: number; per_hour: number }
>

export const fetchResources = (worldId: number, token: string | null) =>
  apiFetch<Resources>(`/worlds/${worldId}/resources`, { token })

export const fetchCastle = (
  worldId: number,
  territoryId: number,
  token: string | null,
) => apiFetch<Castle>(`/worlds/${worldId}/castles/${territoryId}`, { token })

export const fetchWorlds = (token: string | null) =>
  apiFetch<WorldSummary[]>('/worlds', { token })

export const fetchWorldMap = (worldId: number, token: string | null) =>
  apiFetch<WorldMap>(`/worlds/${worldId}/map`, { token })
