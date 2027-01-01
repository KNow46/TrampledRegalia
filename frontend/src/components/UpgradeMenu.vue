<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, useTemplateRef } from 'vue'

import ProgressBar from '@/components/ProgressBar.vue'
import { formatDuration } from '@/services/time'
import {
  type CastleBuilding,
  RESOURCES,
  type Resources,
} from '@/services/worlds'

const props = defineProps<{
  building: CastleBuilding
  image: string
  resources: Resources | null
  /** Of the upgrade under way, or null. */
  progress: { value: number; secondsLeft: number } | null
  pending: boolean
  errorMessage: string
  /** The image is a whole hex, without transparent margins. */
  tile?: boolean
}>()
const emit = defineEmits<{ close: []; upgrade: [] }>()
const closeButton = useTemplateRef('closeButton')

const iconUrl = (name: string) =>
  `${import.meta.env.BASE_URL}images/resources/${name}.png`

const costs = computed(() =>
  RESOURCES.flatMap((name) => {
    const amount = props.building.upgrade?.cost[name]
    if (!amount) return []
    const missing = props.resources
      ? props.resources[name].amount < amount
      : false
    return [{ name, amount, missing }]
  }),
)
const affordable = computed(() => costs.value.every((cost) => !cost.missing))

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
      class="upgrade-menu game-frame"
      role="dialog"
      aria-modal="true"
      aria-labelledby="upgrade-title"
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
      <h2 id="upgrade-title">
        {{ $t(`buildings.${building.building_type}`) }}
      </h2>
      <p class="levels">
        <template v-if="building.level === 0">
          {{ $t('upgrade.notBuilt') }}
        </template>
        <template v-else>
          {{ $t('castle.level', { level: building.level }) }}
          <template v-if="building.upgrade">
            → {{ building.level + 1 }}
          </template>
        </template>
      </p>

      <img
        class="picture"
        :class="{ tile }"
        :src="image"
        alt=""
        draggable="false"
      />

      <h3>{{ $t('upgrade.stats') }}</h3>
      <p v-if="building.production" class="production">
        <img
          :src="iconUrl(building.production.resource)"
          :alt="$t(`resources.${building.production.resource}`)"
        />
        +{{ building.production.per_hour }}/h
        <template v-if="building.production.next_per_hour !== null">
          → <strong>+{{ building.production.next_per_hour }}/h</strong>
        </template>
      </p>
      <p v-else-if="building.training_speed">
        {{ $t('upgrade.trainingSpeed') }}: +{{
          building.training_speed.percent
        }}%
        <template v-if="building.training_speed.next_percent !== null">
          → <strong>+{{ building.training_speed.next_percent }}%</strong>
        </template>
      </p>
      <p v-else class="muted">{{ $t('upgrade.noStats') }}</p>

      <template v-if="building.upgrade">
        <h3>{{ $t('upgrade.cost') }}</h3>
        <ul class="costs">
          <li
            v-for="cost in costs"
            :key="cost.name"
            :class="{ missing: cost.missing && !progress }"
          >
            <img
              :src="iconUrl(cost.name)"
              :alt="$t(`resources.${cost.name}`)"
            />
            {{ cost.amount }}
          </li>
        </ul>

        <div v-if="progress" class="building-now">
          <p>
            {{ $t('upgrade.inProgress') }} ·
            {{ formatDuration(progress.secondsLeft) }}
          </p>
          <ProgressBar :value="progress.value" />
        </div>
        <template v-else>
          <p class="muted">
            {{ $t('upgrade.time') }}:
            {{ formatDuration(building.upgrade.duration_seconds) }}
          </p>
          <button
            type="button"
            class="button"
            :disabled="pending || !affordable"
            @click="emit('upgrade')"
          >
            {{ $t(building.level === 0 ? 'upgrade.build' : 'upgrade.upgrade') }}
          </button>
          <p v-if="!affordable" class="missing">
            {{ $t('server.notEnoughResources') }}
          </p>
        </template>
      </template>
      <p v-else class="muted">{{ $t('server.maxLevel') }}</p>

      <p v-if="errorMessage" class="alert error">{{ errorMessage }}</p>
      <!-- What else can be done in this building. -->
      <slot />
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

.upgrade-menu {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  width: min(100%, 360px);
  max-height: calc(100dvh - 24px);
  overflow-y: auto;
  padding: 18px 20px 22px;
  border-radius: 12px;
  text-align: center;
}

h2 {
  font-family: var(--font-display);
  color: var(--color-heading);
}

h3 {
  font-size: 0.95rem;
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

.picture {
  flex-shrink: 0;
  width: min(100%, 220px);
  aspect-ratio: 1;
  /* The images have wide transparent margins. */
  margin-block: -24px;
  scale: 1.15;
  pointer-events: none;
}

.picture.tile {
  margin: 0;
  scale: 1;
  object-fit: contain;
}

.muted {
  color: var(--color-muted);
}

.costs {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 14px;
  padding: 0;
  list-style: none;
}

.costs li {
  display: flex;
  align-items: center;
  gap: 4px;
  font-weight: 700;
}

.production {
  display: flex;
  align-items: center;
  gap: 6px;
}

.costs img,
.production img {
  width: 26px;
  height: 26px;
  object-fit: contain;
}

.missing {
  color: #ff8a70;
}

.building-now {
  width: 100%;
}
</style>
