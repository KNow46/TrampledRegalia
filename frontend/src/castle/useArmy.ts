import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'

import type { CastleArmy } from '@/services/army'

const messageOf = (error: unknown) =>
  error instanceof Error ? error.message : String(error)

/** Loads the army of a castle and follows its recruitment queue. */
export function useArmy(options: {
  fetch: () => Promise<CastleArmy>
  recruit: (unitType: string, amount: number) => Promise<CastleArmy>
  cancel: (orderId: number) => Promise<CastleArmy>
}) {
  const army = shallowRef<CastleArmy | null>(null)
  const error = ref('')
  const pending = ref(false)
  /** Raised after every order, as it changes the resources. */
  const ordersVersion = ref(0)

  const now = ref(Date.now())
  /** When the next unit is ready, on this device's clock. */
  const nextUnitAt = ref<number | null>(null)
  let loading = false
  let retryAt = 0

  function show(next: CastleArmy) {
    now.value = Date.now()
    const seconds = next.queue[0]?.next_unit_in
    nextUnitAt.value = seconds == null ? null : now.value + seconds * 1000
    army.value = next
  }

  async function load() {
    loading = true
    try {
      show(await options.fetch())
      retryAt = 0
    } catch (failure) {
      error.value = messageOf(failure)
      retryAt = Date.now() + 10_000
    } finally {
      loading = false
    }
  }

  /** An order placed or cancelled. */
  async function change(request: () => Promise<CastleArmy>) {
    pending.value = true
    error.value = ''
    try {
      show(await request())
    } catch (failure) {
      error.value = messageOf(failure)
    } finally {
      pending.value = false
      ordersVersion.value++
    }
  }

  const recruit = (unitType: string, amount: number) =>
    change(() => options.recruit(unitType, amount))
  const cancel = (orderId: number) => change(() => options.cancel(orderId))

  const secondsToNextUnit = computed(() =>
    nextUnitAt.value === null
      ? null
      : Math.max(0, Math.ceil((nextUnitAt.value - now.value) / 1000)),
  )

  const timer = window.setInterval(() => {
    now.value = Date.now()
    if (!loading && now.value >= retryAt && secondsToNextUnit.value === 0) {
      void load()
    }
  }, 500)

  onMounted(load)
  onBeforeUnmount(() => window.clearInterval(timer))

  return {
    army,
    error,
    pending,
    ordersVersion,
    secondsToNextUnit,
    recruit,
    cancel,
    reload: load,
  }
}
