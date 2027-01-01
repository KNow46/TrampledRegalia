<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'

import { useBuildings } from '@/castle/useBuildings'
import UpgradeMenu from '@/components/UpgradeMenu.vue'
import { TILE_IMAGES, tileKey } from '@/map/tiles'
import {
  type CastleBuilding,
  fetchTerritory,
  type Resources,
  startFieldUpgrade,
} from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{
  worldId: number
  territoryId: number
  /** Position of the territory, which picks the version of its pictures. */
  q: number
  r: number
  resources: Resources | null
}>()
const emit = defineEmits<{
  close: []
  /** The building of the territory, also while it is being built. */
  changed: [building: CastleBuilding]
  resourcesChanged: []
}>()
const authStore = useAuthStore()

// The same picture as the map will show.
const imageUrl = (type: string) =>
  `${import.meta.env.BASE_URL}images/${TILE_IMAGES[tileKey(type, props.q, props.r)]}`

const selected = shallowRef<string | null>(null)
const closeButton = ref<HTMLButtonElement | null>(null)

const { state, loadError, upgradeError, pending, progressOf, upgrade } =
  useBuildings({
    fetch: () =>
      fetchTerritory(props.worldId, props.territoryId, authStore.token),
    start: async (type) => {
      try {
        return await startFieldUpgrade(
          props.worldId,
          props.territoryId,
          type,
          authStore.token,
        )
      } finally {
        emit('resourcesChanged')
      }
    },
    onState: ({ buildings }) => {
      // Level 0 without a running upgrade is only an offer to build.
      const standing = buildings.find(
        ({ level, upgrade }) => level || upgrade?.remaining_seconds != null,
      )
      if (!standing) return
      selected.value = standing.building_type
      // A finished upgrade changes the production.
      emit('resourcesChanged')
      emit('changed', standing)
    },
  })

const menu = computed(() => {
  const building = state.value?.buildings.find(
    ({ building_type }) => building_type === selected.value,
  )
  if (!building) return null
  return {
    building,
    image: imageUrl(building.building_type),
    progress: progressOf(building),
  }
})

// The upgrade menu handles Escape itself.
function closeOnEscape(event: KeyboardEvent) {
  if (event.key === 'Escape' && !menu.value) emit('close')
}

onMounted(() => {
  window.addEventListener('keydown', closeOnEscape)
  closeButton.value?.focus()
})
onBeforeUnmount(() => window.removeEventListener('keydown', closeOnEscape))
</script>

<template>
  <UpgradeMenu
    v-if="menu"
    :key="menu.building.building_type"
    v-bind="menu"
    tile
    :resources="resources"
    :pending="pending"
    :error-message="upgradeError"
    @close="emit('close')"
    @upgrade="upgrade(menu.building.building_type)"
  />
  <div v-else class="backdrop" @click.self="emit('close')">
    <section
      class="chooser game-frame"
      role="dialog"
      aria-modal="true"
      aria-labelledby="chooser-title"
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
      <h2 id="chooser-title">{{ $t('territory.choose') }}</h2>
      <ul v-if="state">
        <li v-for="{ building_type } in state.buildings" :key="building_type">
          <button type="button" @click="selected = building_type">
            <img :src="imageUrl(building_type)" alt="" draggable="false" />
            {{ $t(`buildings.${building_type}`) }}
          </button>
        </li>
      </ul>
      <p v-else-if="loadError" class="alert error">{{ loadError }}</p>
      <p v-else>{{ $t('territory.loading') }}</p>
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

.chooser {
  position: relative;
  width: min(100%, 420px);
  max-height: calc(100dvh - 24px);
  overflow-y: auto;
  padding: 18px 20px 22px;
  border-radius: 12px;
  text-align: center;
}

h2 {
  margin-inline: 24px;
  font-family: var(--font-display);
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

ul {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  padding: 0;
  list-style: none;
}

li button {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 112px;
  padding: 6px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: none;
  color: var(--color-text);
  font: inherit;
  font-weight: 700;
}

li button:hover,
li button:focus-visible {
  border-color: #d4a94f;
}

li img {
  width: 96px;
  height: 110px;
  object-fit: contain;
}
</style>
