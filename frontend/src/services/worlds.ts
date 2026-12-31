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

export const fetchWorlds = (token: string | null) =>
  apiFetch<WorldSummary[]>('/worlds', { token })

export const fetchWorldMap = (worldId: number, token: string | null) =>
  apiFetch<WorldMap>(`/worlds/${worldId}/map`, { token })
