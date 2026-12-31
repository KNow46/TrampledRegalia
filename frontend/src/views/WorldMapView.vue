<script setup lang="ts">
import { onMounted, ref, shallowRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import WorldCanvas from '@/components/WorldCanvas.vue'
import { fetchWorldMap, type WorldMap } from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()

// shallowRef: thousands of tiles do not need to be reactive one by one.
const map = shallowRef<WorldMap | null>(null)
const errorMessage = ref('')

onMounted(async () => {
  try {
    map.value = await fetchWorldMap(
      Number(route.params.worldId),
      authStore.token,
    )
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : String(error)
  }
})
</script>

<template>
  <main class="map-view">
    <WorldCanvas v-if="map" :map="map" />
    <p v-else-if="errorMessage" class="alert error map-message">
      {{ errorMessage }}
    </p>
    <p v-else class="map-message">{{ $t('map.loading') }}</p>

    <RouterLink class="button map-back" to="/dashboard">
      {{ $t('map.back') }}
    </RouterLink>
  </main>
</template>

<style scoped>
.map-view {
  position: fixed;
  inset: 0;
  overflow: hidden;
  background: #1f2a1c;
}

.map-message {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  color: #fff;
}

.map-message.error {
  color: inherit;
}

.map-back {
  position: absolute;
  top: 12px;
  left: 12px;
  text-decoration: none;
}
</style>
