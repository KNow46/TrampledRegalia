<script setup lang="ts">
import { computed, onMounted, ref, shallowRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { fetchWorldMap, type WorldMap } from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()
const worldId = Number(route.params.worldId)
const castleImage = `${import.meta.env.BASE_URL}images/castles/stone_castle_detailed.png`

const map = shallowRef<WorldMap | null>(null)
const errorMessage = ref('')

// Only the player's own castle can be viewed.
const castle = computed(() =>
  map.value?.territories.find(
    (tile) =>
      tile.id === Number(route.params.territoryId) &&
      tile.has_castle &&
      tile.owner_id === map.value?.player_id,
  ),
)

onMounted(async () => {
  try {
    map.value = await fetchWorldMap(worldId, authStore.token)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : String(error)
  }
})
</script>

<template>
  <main class="castle-view">
    <!-- The stage has the image's shape and covers the screen. Place buildings
         inside it in percentages, and they will stay aligned on every screen. -->
    <div v-if="castle" class="stage">
      <img :src="castleImage" :alt="$t('castle.title')" />
    </div>
    <p v-else-if="errorMessage" class="alert error">{{ errorMessage }}</p>
    <p v-else-if="map" class="message">{{ $t('castle.notFound') }}</p>
    <p v-else class="message">{{ $t('castle.loading') }}</p>

    <RouterLink
      class="button ghost castle-back"
      :to="{ name: 'world-map', params: { worldId } }"
    >
      {{ $t('castle.back') }}
    </RouterLink>
  </main>
</template>

<style scoped>
.castle-view {
  position: fixed;
  inset: 0;
  display: grid;
  place-items: center;
  container-type: size;
  overflow: hidden;
  background: var(--color-night);
}

.stage {
  /* The image is square: its side is the longer side of the screen. */
  --size: max(100cqw, 100cqh);
  /* Where the middle of the castle is, measured from the top of the image. */
  --focus-y: 0.54;

  position: absolute;
  width: var(--size);
  height: var(--size);
  /* Landscape crops the top and bottom, portrait crops the sides. */
  left: calc(50cqw - var(--size) / 2);
  /* Centre the castle, but never leave a gap above or below the image. */
  top: clamp(100cqh - var(--size), 50cqh - var(--size) * var(--focus-y), 0px);
}

.stage img {
  display: block;
  width: 100%;
  height: 100%;
}

.message {
  color: var(--color-text);
}

.castle-back {
  position: absolute;
  top: 12px;
  left: 12px;
}
</style>
