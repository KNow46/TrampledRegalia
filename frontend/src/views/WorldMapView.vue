<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import ResourceBar from '@/components/ResourceBar.vue'
import WorldCanvas from '@/components/WorldCanvas.vue'
import { fetchWorldMap, type Territory, type WorldMap } from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()

// shallowRef: thousands of tiles do not need to be reactive one by one.
const map = shallowRef<WorldMap | null>(null)
const errorMessage = ref('')
const worldId = Number(route.params.worldId)

const menu = ref<{ territoryId: number; x: number; y: number } | null>(null)

function onSelect(selection: { tile: Territory; x: number; y: number } | null) {
  const tile = selection?.tile
  const isOwnCastle = tile?.has_castle && tile.owner_id === map.value?.player_id
  menu.value =
    selection && isOwnCastle
      ? { territoryId: selection.tile.id, x: selection.x, y: selection.y }
      : null
}

function closeOnEscape(event: KeyboardEvent) {
  if (event.key === 'Escape') menu.value = null
}

onMounted(() => window.addEventListener('keydown', closeOnEscape))
onBeforeUnmount(() => window.removeEventListener('keydown', closeOnEscape))

onMounted(async () => {
  try {
    map.value = await fetchWorldMap(worldId, authStore.token)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : String(error)
  }
})
</script>

<template>
  <main class="map-view">
    <WorldCanvas v-if="map" :map="map" @select="onSelect" />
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
        class="button"
        :to="{
          name: 'castle',
          params: { worldId, territoryId: menu.territoryId },
        }"
      >
        {{ $t('map.enterCastle') }}
      </RouterLink>
    </div>

    <ResourceBar :world-id="worldId" />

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
