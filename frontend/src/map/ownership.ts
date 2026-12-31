import type { Territory } from '@/services/worlds'

// To add a relation (ally, enemy...): extend the type, give it a colour
// and return it from territoryRelation. Drawing does not need to change.
export type TerritoryRelation = 'own'

/** RGB channels; the opacity is set when drawing. */
export const RELATION_COLORS: Record<TerritoryRelation, string> = {
  own: '64, 156, 255',
}

/** How the owner of a territory relates to the viewing player; null means no highlight. */
export function territoryRelation(
  territory: Territory,
  playerId: number,
): TerritoryRelation | null {
  if (territory.owner_id === playerId) return 'own'
  return null
}
