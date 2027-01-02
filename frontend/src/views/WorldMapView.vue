<script setup lang="ts">
import {
  computed,
  onBeforeUnmount,
  onMounted,
  ref,
  shallowRef,
  useTemplateRef,
} from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import ArmyPanel from '@/components/ArmyPanel.vue'
import RelationsPanel from '@/components/RelationsPanel.vue'
import ReportsPanel from '@/components/ReportsPanel.vue'
import ResourceBar from '@/components/ResourceBar.vue'
import TerritoryPanel from '@/components/TerritoryPanel.vue'
import WorldCanvas from '@/components/WorldCanvas.vue'
import { spotKey } from '@/map/armies'
import {
  fetchArmies,
  type MapArmy,
  mergeArmies,
  moveArmy,
  splitArmy,
  stopArmy,
} from '@/services/march'
import {
  declareRelation,
  fetchRelations,
  type PlayerRelation,
  type Stance,
  withdrawRelation,
} from '@/services/relations'
import { fetchReports, type ReportSummary } from '@/services/reports'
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

const armies = shallowRef<MapArmy[]>([])
const selectedArmyId = ref<number | null>(null)
const selectedArmy = computed(() =>
  armies.value.find(({ id }) => id === selectedArmyId.value),
)
const armiesHere = computed(() => {
  const selected = selectedArmy.value
  if (!selected) return []
  return armies.value.filter((army) => spotKey(army) === spotKey(selected))
})
const ordering = ref(false)
const armyPending = ref(false)
const armyError = ref('')

function selectArmy(id: number | null) {
  selectedArmyId.value = id
  ordering.value = false
  armyError.value = ''
}

// Answers can come back out of order: one to an older request than the one already
// shown is dropped. Not every older one, as the live event of a command makes the
// map ask again before the command itself is answered.
let armiesRequested = 0
let armiesShown = 0

async function loadArmies(request: () => Promise<MapArmy[]>) {
  const number = ++armiesRequested
  const loaded = await request()
  if (number < armiesShown) return
  armiesShown = number
  armies.value = loaded
}

async function refreshArmies() {
  try {
    await loadArmies(() => fetchArmies(worldId, authStore.token))
  } catch (error) {
    console.error(error)
  }
}

async function command(request: () => Promise<MapArmy[]>) {
  armyPending.value = true
  armyError.value = ''
  try {
    await loadArmies(request)
    return true
  } catch (error) {
    armyError.value = error instanceof Error ? error.message : String(error)
    // It may have failed because the armies are not where they seemed to be.
    await refreshArmies()
    return false
  } finally {
    armyPending.value = false
  }
}

function sendSelected(tile: Territory) {
  const army = selectedArmy.value
  if (!army?.own || armyPending.value) return
  ordering.value = false
  menu.value = null
  void command(() => moveArmy(worldId, army.id, tile.id, authStore.token))
}

function stopSelected() {
  const id = selectedArmyId.value!
  void command(() => stopArmy(worldId, id, authStore.token))
}

function mergeSelected() {
  const id = selectedArmyId.value!
  void command(() => mergeArmies(worldId, id, authStore.token))
}

async function splitSelected(units: Record<string, number>) {
  const id = selectedArmyId.value!
  const known = new Set(armies.value.map((army) => army.id))
  if (await command(() => splitArmy(worldId, id, units, authStore.token))) {
    // The detached part, ready to be sent somewhere.
    const detached = armies.value.find(
      (army) => army.own && !known.has(army.id),
    )
    if (detached) selectArmy(detached.id)
  }
}

function onSelect(
  selection: {
    tile: Territory
    x: number
    y: number
    armyId: number | null
  } | null,
) {
  // Also sent when the map starts to be dragged, which keeps the army selected.
  if (selection) {
    if (ordering.value) return sendSelected(selection.tile)
    selectArmy(selection.armyId)
  }
  const isOwn = selection?.tile.owner_id === map.value?.player_id
  menu.value = selection && isOwn ? selection : null
}

const relationList = shallowRef<PlayerRelation[]>([])
const relations = computed(
  () =>
    new Map(relationList.value.map((item) => [item.player_id, item.relation])),
)
const showRelations = ref(false)
const relationPending = ref(false)
const relationError = ref('')

// As with the armies, an answer to an older request must not replace a newer one.
let relationsRequested = 0
let relationsShown = 0

async function loadRelations(request: () => Promise<PlayerRelation[]>) {
  const number = ++relationsRequested
  const loaded = await request()
  if (number < relationsShown) return
  relationsShown = number
  relationList.value = loaded
}

async function refreshRelations() {
  try {
    await loadRelations(() => fetchRelations(worldId, authStore.token))
  } catch (error) {
    console.error(error)
  }
}

async function changeRelation(request: () => Promise<PlayerRelation[]>) {
  relationPending.value = true
  relationError.value = ''
  try {
    await loadRelations(request)
  } catch (error) {
    relationError.value = error instanceof Error ? error.message : String(error)
  } finally {
    relationPending.value = false
  }
}

const declare = (nickname: string, stance: Stance) =>
  changeRelation(() =>
    declareRelation(worldId, nickname, stance, authStore.token),
  )

const withdraw = (playerId: number) =>
  changeRelation(() => withdrawRelation(worldId, playerId, authStore.token))

const reports = shallowRef<ReportSummary[]>([])
const showReports = ref(false)
const unseenReports = computed(
  () => reports.value.filter((report) => !report.seen).length,
)

async function refreshReports() {
  try {
    reports.value = await fetchReports(worldId, authStore.token)
  } catch (error) {
    console.error(error)
  }
}

// Both panels open in the same place.
function toggleReports() {
  showReports.value = !showReports.value
  showRelations.value = false
}

function toggleRelations() {
  showRelations.value = !showRelations.value
  showReports.value = false
}

function markSeen(id: number) {
  reports.value = reports.value.map((report) =>
    report.id === id ? { ...report, seen: true } : report,
  )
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
  if (event.key !== 'Escape') return
  if (ordering.value) ordering.value = false
  else if (menu.value) menu.value = null
  else if (showRelations.value) showRelations.value = false
  else if (showReports.value) showReports.value = false
  else selectArmy(null)
}

onMounted(() => window.addEventListener('keydown', closeOnEscape))
onBeforeUnmount(() => window.removeEventListener('keydown', closeOnEscape))

/** Takes over what changed on the server since the map was loaded. */
async function refreshMap() {
  try {
    const { territories, players } = await fetchWorldMap(
      worldId,
      authStore.token,
    )
    if (map.value) map.value.players = players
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
    onConnect: () => {
      void refreshMap()
      void refreshArmies()
      void refreshRelations()
      void refreshReports()
    },
    on: {
      armies_changed: () => void refreshArmies(),
      relations_changed: () => void refreshRelations(),
      battle_ended: () => {
        void refreshReports()
        // Fewer units eat less.
        resourcesVersion.value++
      },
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
    <WorldCanvas
      v-if="map"
      ref="canvas"
      :class="{ ordering }"
      :map="map"
      :armies="armies"
      :relations="relations"
      :selected-army-id="selectedArmyId"
      @select="onSelect"
      @target="sendSelected"
    />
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
      @loaded="((resources = $event), refreshArmies())"
    />

    <ArmyPanel
      v-if="selectedArmy"
      :army="selectedArmy"
      :relation="relations.get(selectedArmy.owner_id) ?? 'neutral'"
      :here="armiesHere"
      :ordering="ordering"
      :pending="armyPending"
      :error-message="armyError"
      @select="selectArmy"
      @order="ordering = !ordering"
      @stop="stopSelected"
      @split="splitSelected"
      @merge="mergeSelected"
      @close="selectArmy(null)"
    />

    <div class="map-tools">
      <button
        type="button"
        class="button ghost"
        :aria-expanded="showRelations"
        @click="toggleRelations"
      >
        {{ $t('relations.title') }}
      </button>
      <button
        type="button"
        class="button ghost"
        :class="{ unseen: unseenReports }"
        :aria-expanded="showReports"
        @click="toggleReports"
      >
        {{ $t('reports.title') }}
        <template v-if="unseenReports">({{ unseenReports }})</template>
      </button>
    </div>
    <ReportsPanel
      v-if="showReports"
      :world-id="worldId"
      :reports="reports"
      @seen="markSeen"
      @close="showReports = false"
    />
    <RelationsPanel
      v-if="showRelations"
      :relations="relationList"
      :pending="relationPending"
      :error-message="relationError"
      @declare="declare"
      @withdraw="withdraw"
      @close="showRelations = false"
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

.ordering,
.ordering:active {
  cursor: var(--cursor-pointer);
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

/* z-index above the darkened edges and level with the other controls. */
.map-tools {
  position: absolute;
  z-index: 1;
  top: 12px;
  right: 12px;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
}

.map-tools .unseen {
  border-color: var(--color-gold);
  color: var(--color-heading);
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
