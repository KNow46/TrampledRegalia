<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import {
  BACKGROUND,
  BUILDINGS,
  buildingSprite,
  type Sprite,
} from '@/castle/config'
import { loadHitMask, spriteAt } from '@/castle/hitTest'
import AnimatedSprite from '@/components/AnimatedSprite.vue'
import ProgressBar from '@/components/ProgressBar.vue'
import ResourceBar from '@/components/ResourceBar.vue'
import UpgradeMenu from '@/components/UpgradeMenu.vue'
import {
  type Castle,
  type CastleBuilding,
  fetchCastle,
  type Resources,
  startUpgrade,
} from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()
const worldId = Number(route.params.worldId)
const territoryId = Number(route.params.territoryId)
const imageUrl = (path: string) => `${import.meta.env.BASE_URL}images/${path}`

const castle = shallowRef<Castle | null>(null)
const errorMessage = ref('')
const resources = shallowRef<Resources | null>(null)
const resourcesVersion = ref(0)

const hovered = ref<string | null>(null)
const selected = ref<string | null>(null)
const upgradeError = ref('')
const pending = ref(false)

/** When each running upgrade ends, on this device's clock. */
let finishTimes: Record<string, number> = {}
const now = ref(Date.now())
let loading = false
// After a failed load the next try waits 1, 2, 4... up to 30 seconds.
let failures = 0
let retryAt = 0

function show(state: Castle) {
  now.value = Date.now()
  finishTimes = {}
  for (const { building_type, upgrade } of state.buildings) {
    if (upgrade && upgrade.remaining_seconds !== null) {
      finishTimes[building_type] = now.value + upgrade.remaining_seconds * 1000
    }
  }
  castle.value = state

  for (const { building_type, level } of state.buildings) {
    const sprite = buildingSprite(building_type, level)
    if (sprite) loadHitMask(imageUrl(sprite.image))
  }
}

async function load() {
  loading = true
  try {
    show(await fetchCastle(worldId, territoryId, authStore.token))
    failures = 0
    retryAt = 0
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : String(error)
    retryAt = Date.now() + Math.min(30_000, 1000 * 2 ** failures++)
  } finally {
    loading = false
  }
}

const buildings = computed(() => castle.value?.buildings ?? [])

const sprites = computed(() =>
  buildings.value
    .map(({ building_type, level }) => buildingSprite(building_type, level))
    .filter((sprite): sprite is Sprite => sprite !== null)
    .map((sprite) => ({ ...sprite, url: imageUrl(sprite.image) })),
)

function progressOf(building: CastleBuilding) {
  const finishesAt = finishTimes[building.building_type]
  if (!building.upgrade || finishesAt === undefined) return null
  const left = Math.max(0, finishesAt - now.value)
  return {
    value: Math.min(1, 1 - left / (building.upgrade.duration_seconds * 1000)),
    secondsLeft: Math.ceil(left / 1000),
  }
}

/** The badge of a building, or the build icon where there is none yet. */
const markers = computed(() =>
  buildings.value.flatMap((building) => {
    const graphics = BUILDINGS[building.building_type]
    if (!graphics) return []
    const position = building.level ? graphics.label : graphics.site
    return [{ building, position, progress: progressOf(building) }]
  }),
)

const menu = computed(() => {
  const building = buildings.value.find(
    ({ building_type }) => building_type === selected.value,
  )
  if (!building) return null
  // Show how it will look once the next level is built.
  const sprite = buildingSprite(
    building.building_type,
    building.upgrade ? building.level + 1 : building.level,
  )
  return {
    building,
    image: sprite ? imageUrl(sprite.image) : '',
    progress: progressOf(building),
  }
})

function buildingUnder(event: MouseEvent) {
  const stage = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const x = ((event.clientX - stage.left) / stage.width) * 100
  const y = ((event.clientY - stage.top) / stage.height) * 100
  return spriteAt(sprites.value, x, y)?.type ?? null
}

// Badges and build icons are buttons with their own handlers.
const onButton = (event: Event) =>
  (event.target as HTMLElement).closest('button') !== null

function onPointerMove(event: PointerEvent) {
  if (!onButton(event)) hovered.value = buildingUnder(event)
}

function onClick(event: MouseEvent) {
  if (onButton(event)) return
  const type = buildingUnder(event)
  if (type) open(type)
}

function open(type: string) {
  upgradeError.value = ''
  selected.value = type
}

function close() {
  selected.value = null
  hovered.value = null
}

async function upgrade() {
  const type = selected.value
  if (!type) return
  pending.value = true
  upgradeError.value = ''
  try {
    show(await startUpgrade(worldId, territoryId, type, authStore.token))
  } catch (error) {
    upgradeError.value = error instanceof Error ? error.message : String(error)
  } finally {
    pending.value = false
    resourcesVersion.value++
  }
}

const timer = window.setInterval(() => {
  now.value = Date.now()
  // Ask the server for the new level once an upgrade has run out.
  if (
    !loading &&
    now.value >= retryAt &&
    Object.values(finishTimes).some((time) => time <= now.value)
  ) {
    void load()
  }
}, 500)

onMounted(load)
onBeforeUnmount(() => window.clearInterval(timer))
</script>

<template>
  <main class="castle-view">
    <!-- The stage has the background's shape and covers the screen. Buildings are
         placed on it in percent, so they stay aligned on every screen. -->
    <div
      v-if="castle"
      class="stage"
      :class="{ pointing: hovered }"
      :style="{
        '--ratio': BACKGROUND.aspectRatio,
        '--focus-y': BACKGROUND.focusY,
      }"
      @pointermove="onPointerMove"
      @pointerleave="hovered = null"
      @click="onClick"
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
          :class="{ highlighted: hovered === sprite.type }"
          draggable="false"
          :src="sprite.url"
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

      <button
        v-for="{ building, position, progress } in markers"
        :key="building.building_type"
        type="button"
        :class="[
          building.level ? 'level' : 'site',
          { highlighted: hovered === building.building_type },
        ]"
        :style="{ left: `${position.x}%`, top: `${position.y}%` }"
        :aria-label="$t(`buildings.${building.building_type}`)"
        :title="$t(`buildings.${building.building_type}`)"
        @pointerenter="hovered = building.building_type"
        @pointerleave="hovered = null"
        @click="open(building.building_type)"
      >
        <template v-if="building.level">
          {{ $t('castle.level', { level: building.level }) }}
        </template>
        <template v-else>
          <img
            :src="
              imageUrl(
                hovered === building.building_type
                  ? 'ui/build_icon_hovered.png'
                  : 'ui/build_icon.png',
              )
            "
            alt=""
            draggable="false"
          />
        </template>
        <ProgressBar v-if="progress" :value="progress.value" />
      </button>
    </div>
    <p v-else-if="errorMessage" class="alert error">{{ errorMessage }}</p>
    <p v-else class="message">{{ $t('castle.loading') }}</p>

    <ResourceBar
      :world-id="worldId"
      :version="resourcesVersion"
      @loaded="resources = $event"
    />

    <RouterLink
      class="button ghost castle-back"
      :to="{ name: 'world-map', params: { worldId } }"
    >
      {{ $t('castle.back') }}
    </RouterLink>

    <UpgradeMenu
      v-if="menu"
      :key="menu.building.building_type"
      v-bind="menu"
      :resources="resources"
      :pending="pending"
      :error-message="upgradeError"
      @close="close"
      @upgrade="upgrade"
    />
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

.stage.pointing {
  cursor: var(--cursor-pointer);
}

/* The shadows follow the drawn shape, which outlines the building. */
.building.highlighted {
  filter: drop-shadow(0 0 1px rgb(255 233 168 / 70%))
    drop-shadow(0 0 3px rgb(255 200 80 / 35%));
}

.level,
.site {
  position: absolute;
  z-index: 40;
  translate: -50% -50%;
}

.level {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 1px 8px;
  border: 1px solid #d4a94f;
  border-radius: 12px;
  background: rgb(20 14 8 / 80%);
  color: var(--color-text);
  font: inherit;
  font-size: 0.75rem;
  font-weight: 700;
  white-space: nowrap;
}

.level.highlighted {
  border-color: #ffe9a8;
  box-shadow: 0 0 8px rgb(255 200 80 / 80%);
}

.site {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: max(6%, 48px);
  padding: 0;
  border: 0;
  background: none;
}

.site img {
  width: 100%;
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
