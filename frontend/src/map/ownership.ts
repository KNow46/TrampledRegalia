import type { Relation } from '@/services/relations'
import type { Territory } from '@/services/worlds'

/** Relations of other players by their id; those left out are neutral. */
export type Relations = ReadonlyMap<number, Relation>

/** RGB channels; the opacity of a highlight is set when drawing. */
export const RELATION_COLORS: Record<Relation, string> = {
  own: '64, 156, 255',
  ally: '70, 200, 90',
  enemy: '225, 60, 45',
  neutral: '215, 215, 215',
}

/** How the owner of something relates to the viewing player. */
export function relationTo(
  ownerId: number,
  playerId: number,
  relations: Relations,
): Relation {
  if (ownerId === playerId) return 'own'
  return relations.get(ownerId) ?? 'neutral'
}

export const territoryRelation = (
  territory: Territory,
  playerId: number,
  relations: Relations,
): Relation | null =>
  territory.owner_id === null
    ? null
    : relationTo(territory.owner_id, playerId, relations)
