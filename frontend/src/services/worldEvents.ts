import { ApiError, apiStream } from '@/services/api'

// The events of backend/app/schemas/events.py. To add one: its interface here,
// in the WorldEvent union, and a handler where watchWorld is called.
export interface TerritoryChanged {
  type: 'territory_changed'
  territory_id: number
  building_type: string | null
}

/** Only sent to the player who is building. */
export interface ConstructionStarted {
  type: 'construction_started'
  territory_id: number
  building_type: string
  duration_seconds: number
  remaining_seconds: number
}

/** Only sent to the owner of the armies. */
export interface ArmiesChanged {
  type: 'armies_changed'
}

/** Only sent to the two players concerned. */
export interface RelationsChanged {
  type: 'relations_changed'
}

/** Only sent to those who took part: a new report is there. */
export interface BattleEnded {
  type: 'battle_ended'
}

export type WorldEvent =
  | TerritoryChanged
  | ConstructionStarted
  | ArmiesChanged
  | RelationsChanged
  | BattleEnded

/** A function for each type of event a view cares about. */
export type WorldEventHandlers = {
  [Type in WorldEvent['type']]?: (
    event: Extract<WorldEvent, { type: Type }>,
  ) => void
}

/** Listens until the returned function is called, reconnecting when needed. */
export function watchWorld(
  worldId: number,
  token: string | null,
  handlers: {
    /** Also after every reconnection: changes may have been missed. */
    onConnect: () => void
    on: WorldEventHandlers
  },
): () => void {
  const controller = new AbortController()
  let timer = 0
  let failures = 0

  async function listen() {
    try {
      await apiStream(`/worlds/${worldId}/events`, {
        token,
        signal: controller.signal,
        onOpen: () => {
          failures = 0
          handlers.onConnect()
        },
        onData: (data) => {
          const event = data as WorldEvent
          // Types without a handler are ignored.
          const handle = handlers.on[event.type] as
            ((event: WorldEvent) => void) | undefined
          handle?.(event)
        },
      })
    } catch (error) {
      if (controller.signal.aborted) return
      // Logged out or not a player here: trying again would not help.
      if (error instanceof ApiError && [401, 403, 404].includes(error.status)) {
        return
      }
      failures++
    }
    if (controller.signal.aborted) return
    timer = window.setTimeout(listen, Math.min(30_000, 1000 * 2 ** failures))
  }

  void listen()
  return () => {
    controller.abort()
    window.clearTimeout(timer)
  }
}
