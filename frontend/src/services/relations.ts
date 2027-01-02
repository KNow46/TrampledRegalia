import { apiFetch } from '@/services/api'

export type Stance = 'ally' | 'enemy'
export type Relation = 'own' | 'ally' | 'neutral' | 'enemy'

/** Another player who is not simply a stranger. */
export interface PlayerRelation {
  player_id: number
  nickname: string
  /** What counts in the game. */
  relation: Relation
  /** By this player. */
  declared: Stance | null
  /** By the other one. */
  received: Stance | null
}

async function relations(
  worldId: number,
  path: string,
  token: string | null,
  options: { method?: string; body?: unknown } = {},
): Promise<PlayerRelation[]> {
  const result = await apiFetch<{ relations: PlayerRelation[] }>(
    `/worlds/${worldId}/relations${path}`,
    { ...options, token },
  )
  return result.relations
}

export const fetchRelations = (worldId: number, token: string | null) =>
  relations(worldId, '', token)

export const declareRelation = (
  worldId: number,
  nickname: string,
  stance: Stance,
  token: string | null,
) =>
  relations(worldId, '', token, {
    method: 'PUT',
    body: { nickname, stance },
  })

export const withdrawRelation = (
  worldId: number,
  playerId: number,
  token: string | null,
) => relations(worldId, `/${playerId}`, token, { method: 'DELETE' })
