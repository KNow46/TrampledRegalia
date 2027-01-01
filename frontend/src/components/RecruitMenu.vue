<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useTemplateRef } from 'vue'

import UnitModifiers from '@/components/UnitModifiers.vue'
import { type CastleArmy, unitIcon, unitImage } from '@/services/army'
import { formatDuration } from '@/services/time'
import { RESOURCES, type Resources } from '@/services/worlds'

const MAX_AMOUNT = 100

const props = defineProps<{
  army: CastleArmy
  resources: Resources | null
  /** Whether there are barracks to train in. */
  canRecruit: boolean
  secondsToNextUnit: number | null
  pending: boolean
  errorMessage: string
}>()
const emit = defineEmits<{
  close: []
  recruit: [unitType: string, amount: number]
  cancel: [orderId: number]
}>()
/** The unit shown. */
const selected = defineModel<string>({ required: true })
const closeButton = useTemplateRef('closeButton')
const amount = ref(1)

const unit = computed(
  () =>
    props.army.unit_types.find((item) => item.unit_type === selected.value) ??
    props.army.unit_types[0]!,
)
// The field can be empty or hold anything while it is being typed in.
const count = computed(() =>
  Math.min(MAX_AMOUNT, Math.max(1, Math.floor(Number(amount.value)) || 1)),
)
const costs = computed(() =>
  RESOURCES.flatMap((name) => {
    const price = unit.value.cost[name]
    if (!price) return []
    const total = price * count.value
    const missing = props.resources
      ? props.resources[name].amount < total
      : false
    return [{ name, total, missing }]
  }),
)
const affordable = computed(() => costs.value.every((cost) => !cost.missing))

const resourceIcon = (name: string) =>
  `${import.meta.env.BASE_URL}images/resources/${name}.png`

function closeOnEscape(event: KeyboardEvent) {
  if (event.key === 'Escape') emit('close')
}

onMounted(() => {
  window.addEventListener('keydown', closeOnEscape)
  closeButton.value?.focus()
})
onBeforeUnmount(() => window.removeEventListener('keydown', closeOnEscape))
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <section
      class="recruit-menu game-frame"
      role="dialog"
      aria-modal="true"
      aria-labelledby="recruit-title"
    >
      <button
        ref="closeButton"
        type="button"
        class="close"
        :aria-label="$t('upgrade.close')"
        @click="emit('close')"
      >
        ✕
      </button>
      <h2 id="recruit-title">{{ $t('recruit.title') }}</h2>

      <ul class="units">
        <li v-for="item in army.unit_types" :key="item.unit_type">
          <button
            type="button"
            :class="{ active: item.unit_type === unit.unit_type }"
            :aria-pressed="item.unit_type === unit.unit_type"
            :aria-label="$t(`units.${item.unit_type}`)"
            :title="$t(`units.${item.unit_type}`)"
            @click="selected = item.unit_type"
          >
            <img :src="unitIcon(item.unit_type)" alt="" draggable="false" />
            <small>{{ army.units[item.unit_type] ?? 0 }}</small>
          </button>
        </li>
      </ul>

      <h3>{{ $t(`units.${unit.unit_type}`) }}</h3>

      <div class="overview">
        <dl>
          <div>
            <dt>{{ $t('recruit.hp') }}</dt>
            <dd>{{ unit.hp }}</dd>
          </div>
          <div>
            <dt>{{ $t('recruit.damage') }}</dt>
            <dd>{{ unit.damage }}</dd>
          </div>
          <div>
            <dt>{{ $t('recruit.range') }}</dt>
            <dd>{{ $t(`ranges.${unit.range}`) }}</dd>
          </div>
          <div>
            <dt>{{ $t('recruit.defense') }}</dt>
            <dd>+{{ unit.defense_bonus }}%</dd>
          </div>
          <div>
            <dt>{{ $t('recruit.speed') }}</dt>
            <dd>{{ $t('army.speed', { seconds: unit.march_seconds }) }}</dd>
          </div>
          <div>
            <dt>{{ $t('recruit.upkeep') }}</dt>
            <dd class="upkeep">
              <img :src="resourceIcon('food')" :alt="$t('resources.food')" />
              {{ unit.upkeep }}/h
            </dd>
          </div>
        </dl>
        <img
          class="picture"
          :src="unitImage(unit.unit_type)"
          alt=""
          draggable="false"
        />
      </div>

      <div class="chips">
        <UnitModifiers
          :label="$t('recruit.against')"
          :values="unit.damage_against"
        />
        <UnitModifiers
          :label="$t('recruit.from')"
          :values="unit.damage_from"
          more-is-bad
        />
      </div>
      <template v-if="canRecruit">
        <div class="price">
          <ul class="costs">
            <li
              v-for="cost in costs"
              :key="cost.name"
              :class="{ missing: cost.missing }"
            >
              <img
                :src="resourceIcon(cost.name)"
                :alt="$t(`resources.${cost.name}`)"
              />
              {{ cost.total }}
            </li>
          </ul>
          <p class="muted">
            {{ $t('recruit.time') }}:
            {{ formatDuration(unit.seconds * count) }}
          </p>
        </div>
        <form @submit.prevent="emit('recruit', unit.unit_type, count)">
          <input
            v-model="amount"
            type="number"
            min="1"
            :max="MAX_AMOUNT"
            :aria-label="$t('recruit.amount')"
          />
          <button
            type="submit"
            class="button"
            :disabled="pending || !affordable"
          >
            {{ $t('recruit.submit') }}
          </button>
        </form>
        <p v-if="!affordable" class="missing">
          {{ $t('server.notEnoughResources') }}
        </p>
      </template>
      <p v-else class="muted">{{ $t('server.noBarracks') }}</p>
      <p v-if="errorMessage" class="alert error">{{ errorMessage }}</p>

      <template v-if="army.queue.length">
        <h3>{{ $t('recruit.queue') }}</h3>
        <ol class="queue">
          <li v-for="(order, index) in army.queue" :key="order.id">
            <img :src="unitIcon(order.unit_type)" alt="" />
            {{ order.remaining }} × {{ $t(`units.${order.unit_type}`) }}
            <span v-if="index === 0 && secondsToNextUnit !== null">
              {{ formatDuration(secondsToNextUnit) }}
            </span>
            <button
              type="button"
              class="cancel"
              :disabled="pending"
              :aria-label="$t('recruit.cancel')"
              :title="$t('recruit.cancel')"
              @click="emit('cancel', order.id)"
            >
              ✕
            </button>
          </li>
        </ol>
      </template>
    </section>
  </div>
</template>

<style scoped>
.backdrop {
  position: absolute;
  z-index: 60;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 12px;
  background: rgb(10 12 22 / 55%);
}

.recruit-menu {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  width: min(100%, 480px);
  max-height: calc(100dvh - 24px);
  overflow-y: auto;
  padding: 16px 16px 20px;
  border-radius: 12px;
  text-align: center;
}

h2 {
  font-family: var(--font-display);
  color: var(--color-heading);
}

h3 {
  font-size: 1rem;
  color: var(--color-heading);
}

.close {
  position: absolute;
  top: 8px;
  right: 10px;
  border: 0;
  background: none;
  color: var(--color-muted);
  font-size: 1.2rem;
}

ul,
ol {
  margin: 0;
  padding: 0;
  list-style: none;
}

.units {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 4px;
}

.units button {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 50px;
  padding: 3px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: rgb(20 14 8 / 60%);
  color: var(--color-text);
  font: inherit;
}

.units button.active {
  border-color: #ffe9a8;
}

.units img {
  width: 40px;
  height: 40px;
  object-fit: contain;
}

.overview {
  display: flex;
  align-items: center;
  gap: 16px;
  width: 100%;
  text-align: left;
}

.picture {
  flex: 1;
  min-width: 0;
  height: 180px;
  object-fit: contain;
}

dl {
  display: grid;
  flex: 1;
  gap: 4px;
  margin: 0;
}

dl div {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

dt,
.muted {
  color: var(--color-muted);
}

dd {
  margin: 0;
  font-weight: 700;
}

.upkeep {
  display: flex;
  align-items: center;
  gap: 4px;
}

.upkeep img {
  width: 22px;
  height: 22px;
  object-fit: contain;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}

.price {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: center;
  gap: 4px 18px;
}

/* Tiles next to each other, so that a full queue stays short. */
.queue {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 4px 14px;
  font-size: 0.9rem;
}

.costs {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 14px;
  font-weight: 700;
}

.costs li,
.queue li {
  display: flex;
  align-items: center;
  gap: 4px;
}

.costs img,
.queue img {
  width: 26px;
  height: 26px;
  object-fit: contain;
}

.cancel {
  margin-left: 6px;
  padding: 0 8px;
  border: 1px solid #ff8a70;
  border-radius: 6px;
  background: none;
  color: #ff8a70;
  font: inherit;
}

form {
  display: flex;
  gap: 8px;
}

input {
  width: 72px;
  text-align: center;
}

.missing {
  color: #ff8a70;
}
</style>
