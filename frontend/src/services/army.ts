import { apiFetch } from '@/services/api'
import type { RESOURCES } from '@/services/worlds'

export interface UnitType {
  unit_type: string
  cost: Partial<Record<(typeof RESOURCES)[number], number>>
  seconds: number
  /** Food eaten per hour by one unit. */
  upkeep: number
  /** Seconds to cross one hex. */
  march_seconds: number
  hp: number
  damage: number
  range: 'melee' | 'medium' | 'long'
  /** Percent. */
  defense_bonus: number
  /** Unit type -> percent more (positive) or less damage dealt to it. */
  damage_against: Record<string, number>
  /** Unit type -> percent more or less damage taken from it. */
  damage_from: Record<string, number>
}

export interface RecruitmentOrder {
  id: number
  unit_type: string
  remaining: number
  seconds_per_unit: number
  /** null while waiting in the queue. */
  next_unit_in: number | null
}

export interface CastleArmy {
  units: Record<string, number>
  queue: RecruitmentOrder[]
  unit_types: UnitType[]
}

export const unitImage = (unitType: string) =>
  `${import.meta.env.BASE_URL}images/units/${unitType}.webp`

export const unitIcon = (unitType: string) =>
  `${import.meta.env.BASE_URL}images/units/icons/${unitType}.webp`

export const fetchArmy = (
  worldId: number,
  territoryId: number,
  token: string | null,
) =>
  apiFetch<CastleArmy>(`/worlds/${worldId}/castles/${territoryId}/army`, {
    token,
  })

export const recruitUnits = (
  worldId: number,
  territoryId: number,
  order: { unit_type: string; amount: number },
  token: string | null,
) =>
  apiFetch<CastleArmy>(
    `/worlds/${worldId}/castles/${territoryId}/army/recruit`,
    { method: 'POST', body: order, token },
  )

export const cancelRecruitment = (
  worldId: number,
  territoryId: number,
  orderId: number,
  token: string | null,
) =>
  apiFetch<CastleArmy>(
    `/worlds/${worldId}/castles/${territoryId}/army/queue/${orderId}`,
    { method: 'DELETE', token },
  )
