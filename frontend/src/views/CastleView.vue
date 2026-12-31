<script setup lang="ts">
import { computed, onMounted, ref, shallowRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { BACKGROUND, buildingSprite } from '@/castle/config'
import AnimatedSprite from '@/components/AnimatedSprite.vue'
import ResourceBar from '@/components/ResourceBar.vue'
import { type Castle, fetchCastle } from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()
const worldId = Number(route.params.worldId)
const territoryId = Number(route.params.territoryId)
const imageUrl = (path: string) => `${import.meta.env.BASE_URL}images/${path}`

const castle = shallowRef<Castle | null>(null)
const errorMessage = ref('')

const sprites = computed(() =>
  (castle.value?.buildings ?? [])
    .map(({ building_type, level }) => buildingSprite(building_type, level))
    .filter((sprite) => sprite !== null),
)

onMounted(async () => {
  try {
    castle.value = await fetchCastle(worldId, territoryId, authStore.token)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : String(error)
  }
})
</script>

<template>
  <main class="castle-view">
    <!-- The stage has the background's shape and covers the screen. Buildings are
         placed on it in percent, so they stay aligned on every screen. -->
    <div
      v-if="castle"
      class="stage"
      :style="{
        '--ratio': BACKGROUND.aspectRatio,
        '--focus-y': BACKGROUND.focusY,
      }"
    >
      <img
        class="background"
        draggable="false"
        :src="imageUrl(BACKGROUND.image)"
        :alt="$t('castle.title')"
      />
      <template v-for="sprite in sprites" :key="sprite.image">
        <component
          :is="
            sprite.flags || sprite.smoke || sprite.fires
              ? AnimatedSprite
              : 'img'
          "
          class="building"
          draggable="false"
          :src="imageUrl(sprite.image)"
          :flags="sprite.flags"
          :smoke="sprite.smoke"
          :fires="sprite.fires"
          :alt="sprite.type"
          :aria-label="sprite.type"
          :style="{
            left: `${sprite.x}%`,
            top: `${sprite.y}%`,
            width: `${sprite.width}%`,
            zIndex: sprite.layer,
          }"
        />
      </template>
      <span
        v-for="sprite in sprites"
        :key="`${sprite.type}-level`"
        class="level"
        :style="{ left: `${sprite.label.x}%`, top: `${sprite.label.y}%` }"
      >
        {{ $t('castle.level', { level: sprite.level }) }}
      </span>
    </div>
    <p v-else-if="errorMessage" class="alert error">{{ errorMessage }}</p>
    <p v-else class="message">{{ $t('castle.loading') }}</p>

    <ResourceBar :world-id="worldId" />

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
  /* Dragging must not highlight the picture or the level badges. */
  user-select: none;
}

.stage {
  /* Cover the screen while keeping the background's proportions. */
  --width: max(100cqw, 100cqh * var(--ratio));
  --height: calc(var(--width) / var(--ratio));

  position: absolute;
  width: var(--width);
  height: var(--height);
  /* Landscape crops the top and bottom, portrait crops the sides. */
  left: calc(50cqw - var(--width) / 2);
  /* Centre the focus point, but never leave a gap above or below the image. */
  top: clamp(
    100cqh - var(--height),
    50cqh - var(--height) * var(--focus-y),
    0px
  );
}

.background {
  display: block;
  width: 100%;
  height: 100%;
}

.building {
  position: absolute;
  translate: -50% -50%;
  pointer-events: none;
}

.level {
  position: absolute;
  z-index: 40;
  translate: -50% -50%;
  padding: 1px 8px;
  border: 1px solid #d4a94f;
  border-radius: 999px;
  background: rgb(20 14 8 / 80%);
  color: var(--color-text);
  font-size: 0.75rem;
  font-weight: 700;
  white-space: nowrap;
  pointer-events: none;
}

.message {
  color: var(--color-text);
}

.castle-back {
  z-index: 50;
  position: absolute;
  top: 12px;
  left: 12px;
}
</style>
