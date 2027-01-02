<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'

import { secondsLeft, unitCount } from '@/map/armies'
import { unitIcon } from '@/services/army'
import type { MapArmy } from '@/services/march'
import type { Relation } from '@/services/relations'
import { formatDuration } from '@/services/time'

const props = defineProps<{
  army: MapArmy
  /** Of the army's owner; only shown for others' armies. */
  relation: Relation
  /** All armies at the same place, this one included. */
  here: MapArmy[]
  /** Waiting for the player to click the destination. */
  ordering: boolean
  pending: boolean
  errorMessage: string
}>()
const emit = defineEmits<{
  select: [armyId: number]
  order: []
  stop: []
  split: [units: Record<string, number>]
  merge: []
  close: []
}>()

const now = ref(Date.now())
const timer = window.setInterval(() => (now.value = Date.now()), 500)
onBeforeUnmount(() => window.clearInterval(timer))

const splitting = ref(false)
const taken = reactive<Record<string, number>>({})

function toggleSplit() {
  splitting.value = !splitting.value
  for (const unitType of Object.keys(taken)) delete taken[unitType]
}

// Another army, or this one has changed: what was typed no longer fits.
watch(
  () => [props.army.id, props.army.fighting, JSON.stringify(props.army.units)],
  () => splitting.value && toggleSplit(),
)

const chosen = computed(() =>
  Object.fromEntries(
    Object.entries(taken).filter(([, amount]) => Number(amount) > 0),
  ),
)
const canSplit = computed(() => {
  const count = unitCount(chosen.value)
  return (
    count > 0 &&
    count < unitCount(props.army.units) &&
    Object.entries(chosen.value).every(
      ([unitType, amount]) =>
        Number.isInteger(amount) && amount <= (props.army.units[unitType] ?? 0),
    )
  )
})

const marching = computed(() => props.army.arrives_in !== null)
const standing = computed(() => props.army.next_territory_id === null)
</script>

<template>
  <section class="army-panel game-frame" aria-labelledby="army-title">
    <button
      type="button"
      class="close"
      :aria-label="$t('upgrade.close')"
      @click="emit('close')"
    >
      ✕
    </button>
    <h2 id="army-title">{{ $t('army.title') }}</h2>

    <div v-if="here.length > 1" class="tabs">
      <button
        v-for="(item, index) in here"
        :key="item.id"
        type="button"
        :class="{ active: item.id === army.id }"
        :aria-pressed="item.id === army.id"
        @click="emit('select', item.id)"
      >
        {{ index + 1 }} ({{ item.size }})
      </button>
    </div>

    <p v-if="!army.own" class="owner" :class="relation">
      {{ $t('army.owner', { name: army.owner }) }} ·
      {{ $t(`relations.is.${relation}`) }} ·
      {{ $t('army.size', { count: army.size }) }}
    </p>

    <p class="status">
      <template v-if="army.fighting">{{ $t('army.fighting') }}</template>
      <template v-else-if="marching && !army.own">
        {{ $t('army.onTheMarch') }}
      </template>
      <template v-else-if="marching">
        {{
          $t('army.marching', {
            time: formatDuration(secondsLeft(army, now)),
          })
        }}
      </template>
      <template v-else-if="standing">{{ $t('army.standing') }}</template>
      <template v-else>{{ $t('army.stopped') }}</template>
      <template v-if="army.own">
        · {{ $t('army.speed', { seconds: army.seconds_per_hex }) }}
      </template>
    </p>

    <ul>
      <li v-for="(amount, unitType) in army.units" :key="unitType">
        <img :src="unitIcon(String(unitType))" alt="" />
        <span>{{ $t(`units.${unitType}`) }}</span>
        <strong>{{ amount }}</strong>
        <input
          v-if="splitting"
          v-model.number="taken[unitType]"
          type="number"
          min="0"
          :max="amount"
          placeholder="0"
          :aria-label="$t('army.take', { unit: $t(`units.${unitType}`) })"
        />
      </li>
    </ul>

    <p v-if="ordering" class="hint">{{ $t('army.chooseTarget') }}</p>
    <p v-if="errorMessage" class="alert error">{{ errorMessage }}</p>

    <div v-if="splitting" class="actions">
      <button
        type="button"
        class="button"
        :disabled="pending || !canSplit"
        @click="emit('split', chosen)"
      >
        {{ $t('army.detach') }}
      </button>
      <button type="button" class="button ghost" @click="toggleSplit">
        {{ $t('army.cancel') }}
      </button>
    </div>
    <div v-else-if="army.own && !army.fighting" class="actions">
      <button
        type="button"
        class="button"
        :disabled="pending"
        @click="emit('order')"
      >
        {{ ordering ? $t('army.cancel') : $t('army.move') }}
      </button>
      <button
        v-if="marching"
        type="button"
        class="button ghost"
        :disabled="pending"
        @click="emit('stop')"
      >
        {{ $t('army.stop') }}
      </button>
      <button
        v-if="standing && unitCount(army.units) > 1"
        type="button"
        class="button ghost"
        :disabled="pending"
        @click="toggleSplit"
      >
        {{ $t('army.split') }}
      </button>
      <button
        v-if="standing && here.length > 1"
        type="button"
        class="button ghost"
        :disabled="pending"
        @click="emit('merge')"
      >
        {{ $t('army.merge') }}
      </button>
    </div>
  </section>
</template>

<style scoped>
.army-panel {
  position: absolute;
  z-index: 46;
  right: 12px;
  bottom: 12px;
  width: min(100% - 24px, 320px);
  max-height: calc(100dvh - 140px);
  overflow-y: auto;
  padding: 12px 16px 16px;
  border-radius: 12px;
}

/* The resource bar is at the bottom there. */
@media (max-width: 960px) {
  .army-panel {
    bottom: 96px;
    max-height: calc(100dvh - 180px);
  }
}

h2 {
  font-family: var(--font-display);
  font-size: 1.2rem;
  color: var(--color-heading);
}

.close {
  position: absolute;
  top: 8px;
  right: 10px;
  border: 0;
  background: none;
  color: var(--color-muted);
  font-size: 1.1rem;
}

.tabs,
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tabs button {
  padding: 2px 10px;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: none;
  color: var(--color-text);
  font: inherit;
}

.tabs button.active {
  border-color: var(--color-gold);
  background: var(--color-wood-light);
}

.owner {
  font-weight: 700;
}

.owner.enemy {
  color: #ff9d85;
}

.owner.ally {
  color: #93dc8c;
}

.status,
.hint {
  margin-block: 6px;
  color: var(--color-muted);
  font-size: 0.9rem;
}

.hint {
  color: var(--color-heading);
}

ul {
  margin-block: 8px 12px;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  align-items: center;
  gap: 8px;
}

li img {
  width: 28px;
  height: 28px;
  object-fit: contain;
}

li span {
  flex: 1;
}

input {
  width: 64px;
}
</style>
