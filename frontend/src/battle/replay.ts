// What a battle replay shows at a moment. Everything follows from the report
// and the time since the start, so pausing and skipping need nothing special.
import type { Report } from '@/services/reports'

export type Side = 'own' | 'enemy'

export const ROUND_MS = 3200
/** The moment in a round when the blows land. */
export const IMPACT_MS = 1800

// When, within a round, shooters and fighters do what.
const DRAW_MS = 500
const LOOSE_MS = 1000
const CHARGE_MS = 1100
const RETREAT_MS = 2200
const REST_MS = 2500
const ARRIVE_MS = 700
// Added before a round: to look at the armies before the first one, and to
// march closer when more units get into range.
const OPENING_MS = 1200
const MARCH_MS = 1500

/** Who shoots from how far: engines only, then archers too, then everybody. */
export type Stage = 0 | 1 | 2

/**
 * Where a unit type stands at every stage: its feet, in percent of the field,
 * for the side on the left (the other one is mirrored). `height` is of the
 * picture. Engines stay where they are, archers stop when they can shoot and
 * the others walk up to the enemy.
 */
export const SLOTS: Record<
  string,
  {
    x: [number, number, number]
    y: number
    height: number
    ranged?: boolean
    idle: number
  }
> = {
  knight: { x: [19, 28, 39], y: 60, height: 35, idle: 2 },
  swordsman: { x: [22, 32, 43], y: 77, height: 31, idle: 2 },
  spearman: { x: [19, 29, 39], y: 95, height: 28, idle: 2 },
  ram: { x: [15, 21, 30], y: 98, height: 24, idle: 0 },
  archer: { x: [13, 22, 22], y: 72, height: 30, ranged: true, idle: 2 },
  ballista: { x: [8, 8, 8], y: 57, height: 26, ranged: true, idle: 0 },
  catapult: { x: [8, 8, 8], y: 97, height: 36, ranged: true, idle: 0 },
}

// Which of the three pictures shows what: getting ready and striking.
const POSES: Record<string, { ready: number; strike: number; after: number }> =
  {
    archer: { ready: 0, strike: 1, after: 2 },
    // The third picture is the one of standing around.
    swordsman: { ready: 0, strike: 1, after: 2 },
    spearman: { ready: 0, strike: 1, after: 2 },
    knight: { ready: 0, strike: 1, after: 2 },
    ballista: { ready: 0, strike: 1, after: 2 },
    catapult: { ready: 0, strike: 1, after: 2 },
    ram: { ready: 0, strike: 1, after: 2 },
  }

const PROJECTILES: Record<
  string,
  { image: string; width: number; arc: number; count: number; spin: number }
> = {
  archer: { image: 'arrow', width: 6, arc: 14, count: 3, spin: 0 },
  ballista: { image: 'bolt', width: 9, arc: 7, count: 1, spin: 0 },
  catapult: { image: 'boulder', width: 2.4, arc: 34, count: 1, spin: 720 },
}

type Counts = Map<string, number>

export interface Round {
  number: number
  ranges: string[]
  stage: Stage
  /** The stage of the round before. */
  from: Stage
  /** Milliseconds before the round itself begins. */
  lead: number
  /** Stacks before the blows of this round land, and after. */
  before: Counts
  after: Counts
  arrivals: { side: Side; units: Record<string, number> }[]
  attackers: Set<string>
  targets: Set<string>
  losses: Counts
  /** Shooting stack -> what it shoots at, the hardest hit first. */
  shots: { from: string; targets: string[] }[]
}

const key = (side: Side, unitType: string) => `${side}:${unitType}`
const parse = (stack: string) => stack.split(':') as [Side, string]

const add = (counts: Counts, stack: string, amount: number) =>
  counts.set(stack, (counts.get(stack) ?? 0) + amount)

export function buildRounds(report: Report): Round[] {
  const sideOf = new Map<number, Side>(
    report.sides.map((side) => [side.player_id, side.ally ? 'own' : 'enemy']),
  )
  const stack = (playerId: number, unitType: string) =>
    key(sideOf.get(playerId) ?? 'enemy', unitType)

  // Who was there from the start: all that was brought, without later arrivals.
  const standing: Counts = new Map()
  for (const side of report.sides)
    for (const [unitType, amount] of Object.entries(side.units))
      add(standing, stack(side.player_id, unitType), amount)
  for (const round of report.rounds)
    for (const arrival of round.arrivals)
      for (const [unitType, amount] of Object.entries(arrival.units))
        add(standing, stack(arrival.player_id, unitType), -amount)

  let previous: Stage | undefined
  return report.rounds.map((round) => {
    const stage: Stage = round.ranges.includes('melee')
      ? 2
      : round.ranges.includes('medium')
        ? 1
        : 0
    const from = previous ?? stage
    const lead =
      previous === undefined ? OPENING_MS : stage > previous ? MARCH_MS : 0
    previous = stage
    for (const arrival of round.arrivals)
      for (const [unitType, amount] of Object.entries(arrival.units))
        add(standing, stack(arrival.player_id, unitType), amount)
    const before = new Map(standing)
    const losses: Counts = new Map()
    for (const loss of round.losses) {
      add(losses, stack(loss.player_id, loss.unit_type), loss.amount)
      add(standing, stack(loss.player_id, loss.unit_type), -loss.amount)
    }
    const shots = new Map<string, Counts>()
    const attackers = new Set<string>()
    const targets = new Set<string>()
    for (const attack of round.attacks) {
      const from = stack(attack.player_id, attack.unit_type)
      const to = stack(attack.target_id, attack.target_type)
      attackers.add(from)
      targets.add(to)
      if (PROJECTILES[attack.unit_type]) {
        if (!shots.has(from)) shots.set(from, new Map())
        add(shots.get(from)!, to, attack.damage)
      }
    }
    return {
      number: round.number,
      ranges: round.ranges,
      stage,
      from,
      lead,
      before,
      after: new Map(standing),
      arrivals: round.arrivals.map((arrival) => ({
        side: sideOf.get(arrival.player_id) ?? 'enemy',
        units: arrival.units,
      })),
      attackers,
      targets,
      losses,
      shots: [...shots].map(([from, damage]) => ({
        from,
        targets: [...damage.keys()].sort(
          (a, b) => damage.get(b)! - damage.get(a)!,
        ),
      })),
    }
  })
}

const between = (time: number, from: number, to: number) =>
  Math.min(1, Math.max(0, (time - from) / (to - from)))

const mirrored = (side: Side, x: number) => (side === 'own' ? x : 100 - x)

export const roundDuration = (round: Round) => round.lead + ROUND_MS

// Times in the functions below are from the start of a round, its lead
// included; `blow` is the time since the round itself has begun.

/** How much of the way to the positions of this round has been walked. */
function walked(round: Round, time: number, calm: boolean) {
  if (calm || !round.lead) return 1
  const progress = between(time, 0, round.lead)
  return progress * progress * (3 - 2 * progress)
}

/** The stacks to draw, `time` milliseconds into a round. */
export function stacksAt(round: Round, time: number, calm: boolean) {
  const blow = time - round.lead
  const landed = blow >= IMPACT_MS
  const progress = walked(round, time, calm)
  return [...round.before.keys()].flatMap((stack) => {
    const [side, unitType] = parse(stack)
    const slot = SLOTS[unitType]
    const count = (landed ? round.after : round.before).get(stack) ?? 0
    const lost = round.losses.get(stack) ?? 0
    // A destroyed stack stays for a moment, to be seen falling.
    const falling = count <= 0 ? between(blow, IMPACT_MS, REST_MS) : 0
    if (!slot || falling >= 1 || (count <= 0 && !lost)) return []

    const pose = POSES[unitType]!
    let frame = slot.idle
    let forward = 0
    const way = slot.x[round.stage] - slot.x[round.from]
    const standing = slot.x[round.from] + way * progress
    // Bobbing up and down while on the march.
    const step = way && progress < 1 ? Math.abs(Math.sin(time / 90)) * 1.2 : 0
    if (round.attackers.has(stack)) {
      const strikes = slot.ranged ? LOOSE_MS : CHARGE_MS
      if (blow >= DRAW_MS && blow < strikes) frame = pose.ready
      else if (blow >= strikes && blow < RETREAT_MS) frame = pose.strike
      else if (blow >= RETREAT_MS && blow < REST_MS) frame = pose.after
      if (!slot.ranged && !calm)
        forward =
          4 *
          (between(blow, CHARGE_MS, IMPACT_MS - 200) -
            between(blow, RETREAT_MS - 200, REST_MS))
    }

    const arriving = round.arrivals.some(
      (arrival) => arrival.side === side && unitType in arrival.units,
    )
    // Only a whole new stack walks in; an existing one just grows.
    const fresh =
      arriving &&
      round.arrivals.reduce(
        (sum, arrival) =>
          sum + (arrival.side === side ? (arrival.units[unitType] ?? 0) : 0),
        0,
      ) >= (round.before.get(stack) ?? 0)
    if (fresh) forward -= 30 * (1 - between(time, 0, ARRIVE_MS))

    const hit =
      round.targets.has(stack) && blow >= IMPACT_MS && blow < IMPACT_MS + 400
    const shake = hit && !calm ? Math.sin(blow / 25) * 0.6 : 0

    return {
      stack,
      side,
      unitType,
      x: mirrored(side, standing + forward) + shake,
      y: slot.y - step,
      height: slot.height,
      frame,
      count: Math.max(0, count),
      hit,
      falling,
      lost: landed && blow < REST_MS + 400 ? lost : 0,
      rise: between(blow, IMPACT_MS, REST_MS + 400),
    }
  })
}

/** Arrows, bolts and boulders on their way. */
export function projectilesAt(round: Round, time: number, calm: boolean) {
  return round.shots.flatMap(({ from, targets }) => {
    const [side, unitType] = parse(from)
    const shooter = SLOTS[unitType]
    const shot = PROJECTILES[unitType]!
    if (!shooter || calm) return []
    return Array.from({ length: shot.count }, (_, index) => {
      const started = LOOSE_MS + index * 70
      const flown = (time - round.lead - started) / (IMPACT_MS - LOOSE_MS - 100)
      // The arrows of a volley are shared out among the targets.
      const [targetSide, targetType] = parse(targets[index % targets.length]!)
      const target = SLOTS[targetType]
      if (!target || flown < 0 || flown > 1) return []
      const start = {
        x: mirrored(side, shooter.x[round.stage] + 4),
        y: shooter.y - shooter.height * 0.7,
      }
      const end = {
        x: mirrored(targetSide, target.x[round.stage]),
        y: target.y - target.height * 0.45 + (index - 1) * 2,
      }
      const position = (progress: number) => ({
        x: start.x + (end.x - start.x) * progress,
        y:
          start.y +
          (end.y - start.y) * progress -
          shot.arc * 4 * progress * (1 - progress),
      })
      const here = position(flown)
      const next = position(flown + 0.01)
      // The field is 16:9, so a percent of height is shorter than one of width.
      const angle =
        (Math.atan2((next.y - here.y) * 9, (next.x - here.x) * 16) * 180) /
        Math.PI
      return {
        id: `${from}:${index}`,
        image: shot.image,
        width: shot.width,
        ...here,
        angle: shot.spin ? flown * shot.spin : angle,
      }
    }).flat()
  })
}

/** Flashes where blows land and dust where the front lines meet. */
export function effectsAt(round: Round, time: number) {
  const blow = time - round.lead
  const flash = between(blow, IMPACT_MS - 100, IMPACT_MS + 350)
  const hits =
    flash > 0 && flash < 1
      ? [...round.targets].flatMap((stack) => {
          const [side, unitType] = parse(stack)
          const slot = SLOTS[unitType]
          if (!slot) return []
          return {
            id: `hit:${stack}`,
            image: 'hit',
            x: mirrored(side, slot.x[round.stage] + 2),
            y: slot.y - slot.height * 0.5,
            width: 5 + 5 * flash,
            opacity: 1 - flash ** 2,
          }
        })
      : []
  const melee = [...round.attackers].some((stack) => {
    const slot = SLOTS[parse(stack)[1]]
    return slot && !slot.ranged
  })
  const cloud = between(blow, CHARGE_MS + 200, REST_MS + 400)
  if (melee && cloud > 0 && cloud < 1)
    hits.push({
      id: 'dust',
      image: 'dust',
      x: 50,
      y: 82,
      width: 14 + 10 * cloud,
      opacity: 0.6 * Math.sin(Math.PI * cloud),
    })
  return hits
}
