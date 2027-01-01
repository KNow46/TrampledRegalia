<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import {
  BACKGROUND,
  BUILDINGS,
  buildingSprite,
  type Sprite,
} from '@/castle/config'
import { loadHitMask, spriteAt } from '@/castle/hitTest'
import { useArmy } from '@/castle/useArmy'
import { useBuildings } from '@/castle/useBuildings'
import AnimatedSprite from '@/components/AnimatedSprite.vue'
import ProgressBar from '@/components/ProgressBar.vue'
import RecruitMenu from '@/components/RecruitMenu.vue'
import ResourceBar from '@/components/ResourceBar.vue'
import UpgradeMenu from '@/components/UpgradeMenu.vue'
import {
  cancelRecruitment,
  fetchArmy,
  recruitUnits,
  unitIcon,
} from '@/services/army'
import { fetchCastle, type Resources, startUpgrade } from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()
const worldId = Number(route.params.worldId)
const territoryId = Number(route.params.territoryId)
const imageUrl = (path: string) => `${import.meta.env.BASE_URL}images/${path}`

const resources = shallowRef<Resources | null>(null)
const hovered = ref<string | null>(null)
const selected = ref<string | null>(null)

const {
  state: castle,
  loadError: errorMessage,
  upgradeError,
  pending,
  resourcesVersion,
  progressOf,
  upgrade,
} = useBuildings({
  fetch: () => fetchCastle(worldId, territoryId, authStore.token),
  start: (type) => startUpgrade(worldId, territoryId, type, authStore.token),
  onState: ({ buildings }) => {
    for (const { building_type, level } of buildings) {
      const sprite = buildingSprite(building_type, level)
      if (sprite) loadHitMask(imageUrl(sprite.image))
    }
  },
})

const {
  army,
  error: recruitError,
  pending: recruiting,
  ordersVersion,
  secondsToNextUnit,
  recruit,
  cancel: cancelOrder,
  reload: reloadArmy,
} = useArmy({
  fetch: () => fetchArmy(worldId, territoryId, authStore.token),
  recruit: (unit_type, amount) =>
    recruitUnits(worldId, territoryId, { unit_type, amount }, authStore.token),
  cancel: (orderId) =>
    cancelRecruitment(worldId, territoryId, orderId, authStore.token),
})

/** The unit shown in the recruitment menu; null while it is closed. */
const recruitingUnit = ref<string | null>(null)

const garrison = computed(() =>
  Object.entries(army.value?.units ?? {}).map(([type, count]) => ({
    type,
    count,
  })),
)

function openRecruitment(unitType?: string) {
  const type = unitType ?? army.value?.unit_types[0]?.unit_type
  if (!type) return
  close()
  recruitingUnit.value = type
}

const buildings = computed(() => castle.value?.buildings ?? [])
const hasBarracks = computed(() =>
  buildings.value.some(
    ({ building_type, level }) => building_type === 'barracks' && level > 0,
  ),
)

// Training times depend on the barracks.
watch(
  () =>
    buildings.value.find(({ building_type }) => building_type === 'barracks')
      ?.level,
  (level, before) => {
    if (before !== undefined && level !== before) void reloadArmy()
  },
)

const sprites = computed(() =>
  buildings.value
    .map(({ building_type, level }) => buildingSprite(building_type, level))
    .filter((sprite): sprite is Sprite => sprite !== null)
    .map((sprite) => ({ ...sprite, url: imageUrl(sprite.image) })),
)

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

    <!-- The units standing in the castle. -->
    <ul v-if="garrison.length" class="garrison-bar game-frame">
      <li v-for="{ type, count } in garrison" :key="type">
        <button
          type="button"
          :aria-label="`${$t(`units.${type}`)}: ${count}`"
          @click="openRecruitment(type)"
        >
          <img :src="unitIcon(type)" alt="" draggable="false" />
          {{ count }}
        </button>
      </li>
    </ul>

    <ResourceBar
      :world-id="worldId"
      :version="resourcesVersion + ordersVersion"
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
      @upgrade="upgrade(menu.building.building_type)"
    >
      <button
        v-if="
          menu.building.building_type === 'barracks' && menu.building.level > 0
        "
        type="button"
        class="button"
        @click="openRecruitment()"
      >
        {{ $t('recruit.title') }}
      </button>
    </UpgradeMenu>

    <RecruitMenu
      v-if="recruitingUnit && army"
      v-model="recruitingUnit"
      :army="army"
      :resources="resources"
      :can-recruit="hasBarracks"
      :seconds-to-next-unit="secondsToNextUnit"
      :pending="recruiting"
      :error-message="recruitError"
      @close="recruitingUnit = null"
      @recruit="recruit"
      @cancel="cancelOrder"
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

.garrison-bar {
  position: absolute;
  z-index: 45;
  bottom: max(12px, env(safe-area-inset-bottom));
  left: 50%;
  translate: -50% 0;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 4px;
  width: max-content;
  max-width: calc(100% - 16px);
  margin: 0;
  padding: 6px;
  border-radius: 10px;
  list-style: none;
}

.garrison-bar button {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 42px;
  padding: 0;
  border: 0;
  background: none;
  color: var(--color-text);
  font: inherit;
  font-size: 0.75rem;
  font-weight: 700;
}

.garrison-bar img {
  width: 36px;
  height: 36px;
  object-fit: contain;
}

/* On narrow screens the resource bar takes the bottom. */
@media (max-width: 960px) {
  .garrison-bar {
    top: 72px;
    bottom: auto;
  }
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
