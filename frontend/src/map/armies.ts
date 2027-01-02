import type { MapArmy } from '@/services/march'
import type { Relation } from '@/services/relations'

export type ArmyColor = 'blue' | 'green' | 'red' | 'neutral'

export const RELATION_ARMY_COLORS: Record<Relation, ArmyColor> = {
  own: 'blue',
  ally: 'green',
  enemy: 'red',
  neutral: 'neutral',
}

/** Paths relative to public/images/. */
export const ARMY_IMAGES: Record<ArmyColor, string> = {
  blue: 'armies/knight_blue.webp',
  green: 'armies/knight_green.webp',
  red: 'armies/knight_red.webp',
  neutral: 'armies/knight_neutral.webp',
}

export const unitCount = (units: Record<string, number>) =>
  Object.values(units).reduce((sum, amount) => sum + amount, 0)

/** How far a marching army is from territory_id to next_territory_id at `now`. */
export function progressAt(army: MapArmy, now: number) {
  if (army.arrives_in === null) return army.progress
  const done = (now - army.received_at) / (army.arrives_in * 1000 || 1)
  return army.progress + (1 - army.progress) * Math.min(1, Math.max(0, done))
}

/** Seconds until a marching army is where it was sent. */
export function secondsLeft(army: MapArmy, now: number) {
  const toNext = (army.arrives_in ?? 0) - (now - army.received_at) / 1000
  return Math.ceil(
    Math.max(0, toNext) + army.path.length * army.seconds_per_hex,
  )
}

/** Armies with the same key are at the same place and share a token. */
export const spotKey = (army: MapArmy) =>
  army.arrives_in === null
    ? `${army.owner}:${army.territory_id}:${army.next_territory_id}:${army.progress.toFixed(2)}`
    : `army:${army.id}`
