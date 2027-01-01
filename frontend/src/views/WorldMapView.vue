<script setup lang="ts">
import {
  onBeforeUnmount,
  onMounted,
  ref,
  shallowRef,
  useTemplateRef,
} from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import ResourceBar from '@/components/ResourceBar.vue'
import TerritoryPanel from '@/components/TerritoryPanel.vue'
import WorldCanvas from '@/components/WorldCanvas.vue'
import { watchWorld } from '@/services/worldEvents'
import {
  type CastleBuilding,
  fetchWorldMap,
  type Resources,
  type Territory,
  type WorldMap,
} from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()

// shallowRef: thousands of tiles do not need to be reactive one by one.
const map = shallowRef<WorldMap | null>(null)
const errorMessage = ref('')
const worldId = Number(route.params.worldId)

const menu = ref<{ tile: Territory; x: number; y: number } | null>(null)

function onSelect(selection: { tile: Territory; x: number; y: number } | null) {
  const isOwn = selection?.tile.owner_id === map.value?.player_id
  menu.value = selection && isOwn ? selection : null
}

// The territory whose buildings are shown.
const territory = shallowRef<Territory | null>(null)
const canvas = useTemplateRef('canvas')
const resources = shallowRef<Resources | null>(null)
const resourcesVersion = ref(0)

function openTerritory() {
  territory.value = menu.value?.tile ?? null
  menu.value = null
}

/** Turns the seconds left into a time on this device's clock. */
function startClock({ construction }: Partial<Territory>) {
  if (construction) {
    construction.finishes_at =
      Date.now() + construction.remaining_seconds * 1000
  }
}

function updateTile(id: number, changes: Partial<Territory>) {
  const tile = map.value?.territories.find((item) => item.id === id)
  if (!tile) return
  startClock(changes)
  Object.assign(tile, changes)
  canvas.value?.redraw()
}

// What the panel of the player's own territory has just learnt.
function onBuildingChanged({ building_type, level, upgrade }: CastleBuilding) {
  if (!territory.value) return
  updateTile(territory.value.id, {
    building_type: level ? building_type : null,
    construction:
      upgrade && upgrade.remaining_seconds !== null
        ? {
            building_type,
            duration_seconds: upgrade.duration_seconds,
            remaining_seconds: upgrade.remaining_seconds,
          }
        : null,
  })
}

function closeOnEscape(event: KeyboardEvent) {
  if (event.key === 'Escape') menu.value = null
}

onMounted(() => window.addEventListener('keydown', closeOnEscape))
onBeforeUnmount(() => window.removeEventListener('keydown', closeOnEscape))

/** Takes over what changed on the server since the map was loaded. */
async function refreshMap() {
  try {
    const { territories } = await fetchWorldMap(worldId, authStore.token)
    const tiles = new Map(map.value?.territories.map((tile) => [tile.id, tile]))
    for (const tile of territories) {
      // The canvas keeps these objects, so they are changed, not replaced.
      startClock(tile)
      Object.assign(tiles.get(tile.id) ?? {}, tile)
    }
    canvas.value?.redraw()
  } catch (error) {
    // The old map stays usable.
    console.error(error)
  }
}

let stopWatching: (() => void) | null = null
let isUnmounted = false

onMounted(async () => {
  try {
    const loaded = await fetchWorldMap(worldId, authStore.token)
    loaded.territories.forEach(startClock)
    map.value = loaded
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : String(error)
    return
  }
  if (isUnmounted) return
  stopWatching = watchWorld(worldId, authStore.token, {
    onConnect: refreshMap,
    on: {
      territory_changed: ({ territory_id, building_type }) =>
        updateTile(territory_id, { building_type, construction: null }),
      construction_started: (event) =>
        updateTile(event.territory_id, { construction: event }),
    },
  })
})

onBeforeUnmount(() => {
  isUnmounted = true
  stopWatching?.()
})
</script>

<template>
  <main class="map-view">
    <WorldCanvas v-if="map" ref="canvas" :map="map" @select="onSelect" />
    <p v-else-if="errorMessage" class="alert error map-message">
      {{ errorMessage }}
    </p>
    <p v-else class="map-message">{{ $t('map.loading') }}</p>

    <div
      v-if="menu"
      class="tile-menu game-frame"
      :style="{ left: `${menu.x}px`, top: `${menu.y}px` }"
    >
      <RouterLink
        v-if="menu.tile.has_castle"
        class="button"
        :to="{
          name: 'castle',
          params: { worldId, territoryId: menu.tile.id },
        }"
      >
        {{ $t('map.enterCastle') }}
      </RouterLink>
      <button v-else type="button" class="button" @click="openTerritory">
        {{
          menu.tile.construction || menu.tile.building_type
            ? $t(
                `buildings.${menu.tile.construction?.building_type ?? menu.tile.building_type}`,
              )
            : $t('upgrade.build')
        }}
      </button>
    </div>

    <ResourceBar
      :world-id="worldId"
      :version="resourcesVersion"
      @loaded="resources = $event"
    />

    <TerritoryPanel
      v-if="territory"
      :key="territory.id"
      :world-id="worldId"
      :territory-id="territory.id"
      :q="territory.q"
      :r="territory.r"
      :resources="resources"
      @close="territory = null"
      @changed="onBuildingChanged"
      @resources-changed="resourcesVersion++"
    />

    <RouterLink class="button ghost map-back" to="/dashboard">
      {{ $t('map.back') }}
    </RouterLink>
  </main>
</template>

<style scoped>
.map-view {
  position: fixed;
  inset: 0;
  overflow: hidden;
  background: var(--color-night);
}

.map-message {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  color: var(--color-text);
}

.map-message.error {
  color: inherit;
}

.tile-menu {
  position: absolute;
  z-index: 1;
  transform: translate(-50%, calc(-100% - 24px));
  padding: 12px 12px 16px;
  border-radius: 10px;
  white-space: nowrap;
}

.map-back {
  position: absolute;
  z-index: 1;
  top: 12px;
  left: 12px;
}

/* Darkened edges draw the eye to the middle of the map. */
.map-view::after {
  content: '';
  position: absolute;
  inset: 0;
  box-shadow: inset 0 0 140px rgb(10 12 22 / 75%);
  pointer-events: none;
}
</style>
