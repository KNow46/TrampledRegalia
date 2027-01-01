import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'

import type { Castle, CastleBuilding } from '@/services/worlds'

const messageOf = (error: unknown) =>
  error instanceof Error ? error.message : String(error)

/** Loads buildings, starts their upgrades and follows the running ones. */
export function useBuildings(options: {
  fetch: () => Promise<Castle>
  start: (buildingType: string) => Promise<Castle>
  /** Called with every state received from the server. */
  onState?: (state: Castle) => void
}) {
  const state = shallowRef<Castle | null>(null)
  const loadError = ref('')
  const upgradeError = ref('')
  const pending = ref(false)
  /** Raised after every upgrade request, as it changes the resources. */
  const resourcesVersion = ref(0)

  /** When each running upgrade ends, on this device's clock. */
  let finishTimes: Record<string, number> = {}
  const now = ref(Date.now())
  let loading = false
  // After a failed load the next try waits 1, 2, 4... up to 30 seconds.
  let failures = 0
  let retryAt = 0

  function show(next: Castle) {
    now.value = Date.now()
    finishTimes = {}
    for (const { building_type, upgrade } of next.buildings) {
      if (upgrade && upgrade.remaining_seconds !== null) {
        finishTimes[building_type] =
          now.value + upgrade.remaining_seconds * 1000
      }
    }
    state.value = next
    options.onState?.(next)
  }

  async function load() {
    loading = true
    try {
      show(await options.fetch())
      failures = 0
      retryAt = 0
    } catch (error) {
      loadError.value = messageOf(error)
      retryAt = Date.now() + Math.min(30_000, 1000 * 2 ** failures++)
    } finally {
      loading = false
    }
  }

  function progressOf(building: CastleBuilding) {
    const finishesAt = finishTimes[building.building_type]
    if (!building.upgrade || finishesAt === undefined) return null
    const left = Math.max(0, finishesAt - now.value)
    return {
      value: Math.min(1, 1 - left / (building.upgrade.duration_seconds * 1000)),
      secondsLeft: Math.ceil(left / 1000),
    }
  }

  async function upgrade(buildingType: string) {
    pending.value = true
    upgradeError.value = ''
    try {
      show(await options.start(buildingType))
    } catch (error) {
      upgradeError.value = messageOf(error)
    } finally {
      pending.value = false
      resourcesVersion.value++
    }
  }

  const timer = window.setInterval(() => {
    now.value = Date.now()
    // Ask the server for the new level once an upgrade has run out.
    if (
      !loading &&
      now.value >= retryAt &&
      Object.values(finishTimes).some((time) => time <= now.value)
    ) {
      void load()
    }
  }, 500)

  onMounted(load)
  onBeforeUnmount(() => window.clearInterval(timer))

  return {
    state,
    loadError,
    upgradeError,
    pending,
    resourcesVersion,
    progressOf,
    upgrade,
  }
}
