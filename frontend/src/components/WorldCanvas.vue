<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

import {
  ARMY_IMAGES,
  type ArmyColor,
  progressAt,
  RELATION_ARMY_COLORS,
  spotKey,
} from '@/map/armies'
import { drawBorder, findKingdoms, type Kingdom } from '@/map/borders'
import {
  forEachVisibleHex,
  HEX_HEIGHT,
  HEX_WIDTH,
  hexAt,
  hexCenter,
  traceHex,
} from '@/map/hex'
import {
  RELATION_COLORS,
  type Relations,
  relationTo,
  territoryRelation,
} from '@/map/ownership'
import { TILE_IMAGES, tileKey } from '@/map/tiles'
import type { MapArmy } from '@/services/march'
import type { Territory, WorldMap } from '@/services/worlds'

const props = defineProps<{
  map: WorldMap
  armies: MapArmy[]
  relations: Relations
  selectedArmyId: number | null
}>()

const emit = defineEmits<{
  /** A click. x, y: the tile's centre on the canvas, for placing a menu. */
  select: [
    selection: {
      tile: Territory
      x: number
      y: number
      /** Set if an army was clicked. */
      armyId: number | null
    } | null,
  ]
  /** A right click: the quick way to send the selected army somewhere. */
  target: [tile: Territory]
}>()

const canvas = ref<HTMLCanvasElement | null>(null)

// Pointer movement, in pixels, below which pressing and releasing is a click.
const CLICK_TOLERANCE = 5

const key = (q: number, r: number) => `${q},${r}`
const territories = new Map<string, Territory>(
  props.map.territories.map((tile) => [key(tile.q, tile.r), tile]),
)
// Rectangle around the centres of all tiles, in world pixels.
const bounds = {
  left: Infinity,
  top: Infinity,
  right: -Infinity,
  bottom: -Infinity,
}
for (const tile of props.map.territories) {
  const { x, y } = hexCenter(tile.q, tile.r)
  bounds.left = Math.min(bounds.left, x)
  bounds.top = Math.min(bounds.top, y)
  bounds.right = Math.max(bounds.right, x)
  bounds.bottom = Math.max(bounds.bottom, y)
}

const tileAt = (q: number, r: number) => territories.get(key(q, r))
// Found again only after the tiles change.
let kingdoms: Kingdom[] | null = null

// Start on the player's castle.
const home = props.map.territories.find(
  (t) => t.has_castle && t.owner_id === props.map.player_id,
)
// World position shown in the middle of the screen.
const camera = home
  ? hexCenter(home.q, home.r)
  : {
      x: (bounds.left + bounds.right) / 2,
      y: (bounds.top + bounds.bottom) / 2,
    }

const byId = new Map(props.map.territories.map((tile) => [tile.id, tile]))

// Where a token is drawn relative to the place of its army, which is marked with
// a dot and stays free to click, and how wide it is. Others' armies are on the
// other side (-x), so that they do not hide the player's own.
const TOKEN = { x: 22, y: 12, width: 42 }
// Of the dot and the number of units.
const ARMY_COLORS: Record<ArmyColor, string> = {
  blue: '#2a6fd6',
  green: '#2e8b3e',
  red: '#c0362a',
  neutral: '#6f6a62',
}
const DOT_RADIUS = { normal: 4, highlighted: 6.5 }
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
// Under the pointer.
let hoveredArmyId: number | null = null
const armyImages: Partial<Record<ArmyColor, HTMLImageElement>> = {}
// Drawn last time, for clicking on them; in world pixels.
let tokens: { x: number; y: number; armyId: number }[] = []

// By the keys of TILE_IMAGES.
const images: Record<string, ImageBitmap> = {}
let frame = 0
let drag: {
  pointerId: number
  startX: number
  startY: number
  x: number
  y: number
  moved: boolean
} | null = null
let resizeObserver: ResizeObserver | null = null
let isUnmounted = false

// Part of the image width cut off at every side of the hexagon. The tiles have
// a frame painted on them; more trimming makes the line between them thinner.
const FRAME_TRIM = 0.008

async function loadImage(path: string) {
  const image = new Image()
  image.src = `${import.meta.env.BASE_URL}images/${path}`
  await image.decode()
  // Scaled down once: sharper and much cheaper than scaling the full image every frame.
  const width = HEX_WIDTH * 2
  const height = Math.round(HEX_HEIGHT * 2)
  const tile = new OffscreenCanvas(width, height)
  const context = tile.getContext('2d')!
  context.beginPath()
  context.moveTo(width / 2, 0)
  context.lineTo(width, height / 4)
  context.lineTo(width, (height * 3) / 4)
  context.lineTo(width / 2, height)
  context.lineTo(0, (height * 3) / 4)
  context.lineTo(0, height / 4)
  context.closePath()
  context.clip()
  // Drawn a bit too large, so that the outer part of the frame falls outside.
  const x = width * FRAME_TRIM
  const y = height * FRAME_TRIM
  context.imageSmoothingQuality = 'high'
  context.drawImage(image, -x, -y, width + 2 * x, height + 2 * y)
  return tile.transferToImageBitmap()
}

// Redraws while a progress bar is on screen.
let progressTimer = 0

function drawProgress(context: CanvasRenderingContext2D, tile: Territory) {
  const { duration_seconds, finishes_at = 0 } = tile.construction!
  const left = Math.max(0, finishes_at - Date.now()) / 1000
  const done = Math.min(1, Math.max(0, 1 - left / duration_seconds))
  const { x, y } = hexCenter(tile.q, tile.r)
  const width = HEX_WIDTH * 0.6
  const top = y + HEX_HEIGHT * 0.18

  context.fillStyle = 'rgba(20, 14, 8, 0.85)'
  context.fillRect(x - width / 2, top, width, 9)
  context.fillStyle = '#e0a83a'
  context.fillRect(x - width / 2, top, width * done, 9)
  context.strokeStyle = '#d4a94f'
  context.lineWidth = 1
  context.strokeRect(x - width / 2, top, width, 9)
}

function centerOf(territoryId: number) {
  const tile = byId.get(territoryId)
  return tile && hexCenter(tile.q, tile.r)
}

function armyPosition(army: MapArmy, now: number) {
  const from = centerOf(army.territory_id)
  if (!from) return null
  const to =
    army.next_territory_id === null ? from : centerOf(army.next_territory_id)
  if (!to) return null
  const done = progressAt(army, now)
  return {
    x: from.x + (to.x - from.x) * done,
    y: from.y + (to.y - from.y) * done,
  }
}

function drawRoute(context: CanvasRenderingContext2D, army: MapArmy) {
  const start = armyPosition(army, Date.now())
  if (!start || army.next_territory_id === null) return
  const points = [army.next_territory_id, ...army.path]
    .map(centerOf)
    .filter((point) => point !== undefined)
  context.beginPath()
  context.moveTo(start.x, start.y)
  for (const { x, y } of points) context.lineTo(x, y)
  context.setLineDash([10, 8])
  context.lineWidth = 4
  context.strokeStyle = '#ffe9b0'
  context.stroke()
  context.setLineDash([])

  const end = points.at(-1)
  if (!end) return
  context.beginPath()
  context.arc(end.x, end.y, 9, 0, Math.PI * 2)
  context.fillStyle = '#ffe9b0'
  context.fill()
}

interface Dot {
  x: number
  y: number
  own: boolean
  color: string
  highlighted: boolean
}

function drawArmies(context: CanvasRenderingContext2D) {
  const now = Date.now()
  const spots = new Map<string, MapArmy[]>()
  for (const army of props.armies) {
    const key = spotKey(army)
    spots.set(key, [...(spots.get(key) ?? []), army])
  }

  tokens = []
  // Where armies fight, by position.
  const fights = new Map<string, { x: number; y: number }>()
  // The player's own last, on top.
  const groups = [...spots.values()].sort(
    (a, b) => Number(a[0]!.own) - Number(b[0]!.own),
  )
  // Drawn after all tokens, so that none of them hides a dot.
  const dots: Dot[] = []
  // Several players at one place are stacked upwards.
  const taken = new Map<string, number>()
  for (const group of groups) {
    const shown =
      group.find(({ id }) => id === props.selectedArmyId) ?? group[0]!
    const position = armyPosition(shown, now)
    const color =
      RELATION_ARMY_COLORS[
        relationTo(shown.owner_id, props.map.player_id, props.relations)
      ]
    const image = armyImages[color]
    if (!position || !image) continue
    const fighting = group.some((army) => army.fighting)
    if (fighting) {
      const spot = `${Math.round(position.x)},${Math.round(position.y)}`
      fights.set(spot, position)
    }
    // Lunging at the enemy, who is on the other side.
    const lunge =
      fighting && !reducedMotion.matches
        ? Math.max(0, Math.sin(now / 130)) * 8 * (shown.own ? -1 : 1)
        : 0
    const x = position.x + (shown.own ? TOKEN.x : -TOKEN.x) + lunge
    const tokenY = position.y + TOKEN.y
    // By where the army is, not the token: a lunging token passing by another
    // one would otherwise be taken for stacked on it, and jump up for a moment.
    const place = `${shown.own}:${Math.round(position.x)},${Math.round(position.y)}`
    const below = taken.get(place) ?? 0
    taken.set(place, below + 1)
    const y = tokenY - below * 20
    dots.push({
      ...position,
      own: shown.own,
      color: ARMY_COLORS[color],
      highlighted: group.some(
        ({ id }) => id === props.selectedArmyId || id === hoveredArmyId,
      ),
    })
    const width = TOKEN.width
    const height = (width * image.height) / image.width

    context.save()
    context.shadowColor =
      shown.id === props.selectedArmyId ? '#ffd45c' : 'rgba(0, 0, 0, 0.7)'
    context.shadowBlur = shown.id === props.selectedArmyId ? 18 : 6
    context.drawImage(image, x - width / 2, y - height / 2, width, height)
    context.restore()

    const count = group.reduce((sum, army) => sum + army.size, 0)
    const label = group.length > 1 ? `${count} ⚑${group.length}` : `${count}`
    context.font = 'bold 12px sans-serif'
    const box = context.measureText(label).width + 8
    context.fillStyle = ARMY_COLORS[color]
    context.fillRect(x - box / 2, y + height / 2 - 5, box, 15)
    context.strokeStyle = '#f0e0bb'
    context.lineWidth = 1
    context.strokeRect(x - box / 2, y + height / 2 - 5, box, 15)
    context.fillStyle = '#fff'
    context.textAlign = 'center'
    context.textBaseline = 'middle'
    context.fillText(label, x, y + height / 2 + 3)

    tokens.push({ x, y, armyId: shown.id })
  }
  drawDots(context, dots)
  for (const position of fights.values()) drawClash(context, position, now)
}

/** Crossed swords with flashing sparks over a battle. */
function drawClash(
  context: CanvasRenderingContext2D,
  { x, y }: { x: number; y: number },
  now: number,
) {
  const beat = reducedMotion.matches ? 0.5 : (now % 600) / 600
  const top = y - 22

  context.save()
  context.translate(x, top)
  context.strokeStyle = `rgba(255, 212, 92, ${1 - beat})`
  context.lineWidth = 3
  context.beginPath()
  for (let ray = 0; ray < 8; ray++) {
    const angle = (ray * Math.PI) / 4
    const from = 12 + beat * 8
    context.moveTo(Math.cos(angle) * from, Math.sin(angle) * from)
    context.lineTo(Math.cos(angle) * (from + 7), Math.sin(angle) * (from + 7))
  }
  context.stroke()
  context.scale(1 + 0.2 * (1 - beat), 1 + 0.2 * (1 - beat))
  context.font = '22px sans-serif'
  context.textAlign = 'center'
  context.textBaseline = 'middle'
  context.shadowColor = '#000'
  context.shadowBlur = 5
  context.fillStyle = '#fff'
  context.fillText('⚔', 0, 0)
  context.restore()
}

function drawDots(context: CanvasRenderingContext2D, dots: Dot[]) {
  // The highlighted ones last, on top.
  dots.sort((a, b) => Number(a.highlighted) - Number(b.highlighted))
  for (const dot of dots) {
    // Own and others' armies at one place: side by side, so that both show.
    const shared = dots.some(
      (other) =>
        other.own !== dot.own &&
        Math.hypot(other.x - dot.x, other.y - dot.y) < DOT_RADIUS.normal,
    )
    const x = dot.x + (shared ? (dot.own ? 1 : -1) * DOT_RADIUS.normal : 0)
    context.beginPath()
    context.arc(
      x,
      dot.y,
      dot.highlighted ? DOT_RADIUS.highlighted : DOT_RADIUS.normal,
      0,
      Math.PI * 2,
    )
    context.fillStyle = dot.color
    context.fill()
    context.lineWidth = dot.highlighted ? 2 : 1.5
    context.strokeStyle = '#fff'
    context.stroke()
  }
}

function draw() {
  frame = 0
  const element = canvas.value
  const context = element?.getContext('2d')
  if (!element || !context) return

  const { clientWidth: width, clientHeight: height } = element
  const scale = window.devicePixelRatio
  context.setTransform(scale, 0, 0, scale, 0, 0)
  context.clearRect(0, 0, width, height)

  const left = camera.x - width / 2
  const top = camera.y - height / 2
  context.translate(-left, -top)

  const highlighted: { tile: Territory; color: string }[] = []
  const underConstruction: Territory[] = []

  forEachVisibleHex(
    { left, top, right: left + width, bottom: top + height },
    (q, r) => {
      const tile = territories.get(key(q, r))
      if (!tile) return
      const relation = territoryRelation(
        tile,
        props.map.player_id,
        props.relations,
      )
      if (relation) {
        highlighted.push({ tile, color: RELATION_COLORS[relation] })
      }
      if (tile.construction) underConstruction.push(tile)
      const look = tile.has_castle
        ? 'castle'
        : (tile.building_type ?? tile.terrain)
      const image =
        images[tileKey(look, q, r)] ?? images[tileKey('plain', q, r)]
      if (!image) return
      const { x, y } = hexCenter(q, r)
      // One extra pixel hides the seams between neighbours.
      context.drawImage(
        image,
        x - HEX_WIDTH / 2,
        y - HEX_HEIGHT / 2,
        HEX_WIDTH + 1,
        HEX_HEIGHT + 1,
      )
    },
  )

  // After all tiles, so that neighbouring images do not cover the highlight.
  for (const { tile, color } of highlighted) {
    drawHighlight(context, tile, color)
  }
  // After all tints, so that none of them covers a neighbour's border.
  for (const { tile, color } of highlighted) {
    drawBorder(context, tile, tileAt, color)
  }
  drawNames(context)
  for (const tile of underConstruction) drawProgress(context, tile)
  const selected = props.armies.find(({ id }) => id === props.selectedArmyId)
  if (selected?.own) drawRoute(context, selected)
  drawArmies(context)

  window.clearTimeout(progressTimer)
  // Marches and battles move all the time.
  const marching = props.armies.some(
    (army) => army.arrives_in !== null || army.fighting,
  )
  if (marching || underConstruction.length) {
    progressTimer = window.setTimeout(requestDraw, marching ? 40 : 500)
  }
}

/** The owner's nickname over every piece of their land. */
function drawNames(context: CanvasRenderingContext2D) {
  kingdoms ??= findKingdoms(territories.values(), tileAt)
  context.font = 'bold 12px sans-serif'
  context.textAlign = 'center'
  context.textBaseline = 'middle'
  for (const { ownerId, tile } of kingdoms) {
    const name = props.map.players[ownerId]
    if (!name) continue
    const relation = relationTo(ownerId, props.map.player_id, props.relations)
    const { x, y } = hexCenter(tile.q, tile.r)
    const top = y - HEX_HEIGHT * 0.34
    const width = context.measureText(name).width + 10
    context.fillStyle = 'rgba(20, 14, 8, 0.75)'
    context.fillRect(x - width / 2, top - 8, width, 16)
    context.fillStyle = `rgb(${RELATION_COLORS[relation]})`
    context.fillRect(x - width / 2, top + 8, width, 2)
    context.fillStyle = '#fff'
    context.fillText(name, x, top)
  }
}

/** A tint over the whole tile: clear in the middle, strongest in the corners. */
function drawHighlight(
  context: CanvasRenderingContext2D,
  tile: Territory,
  color: string,
) {
  const { x, y } = hexCenter(tile.q, tile.r)
  // HEX_HEIGHT / 2 is the distance from the centre to a corner.
  const gradient = context.createRadialGradient(x, y, 0, x, y, HEX_HEIGHT / 2)
  gradient.addColorStop(0, `rgba(${color}, 0)`)
  gradient.addColorStop(0.5, `rgba(${color}, 0.08)`)
  gradient.addColorStop(1, `rgba(${color}, 0.45)`)

  context.fillStyle = gradient
  context.beginPath()
  traceHex(context, tile.q, tile.r)
  context.fill()
}

function requestDraw() {
  frame ||= requestAnimationFrame(draw)
}

function resize() {
  const element = canvas.value
  if (!element) return
  element.width = element.clientWidth * window.devicePixelRatio
  element.height = element.clientHeight * window.devicePixelRatio
  requestDraw()
  // The tiles move on screen, so a menu placed on one would be left behind.
  emit('select', null)
}

/** Keeps the middle of the screen on the map, so it cannot be dragged out of sight. */
function clampCamera() {
  camera.x = Math.min(Math.max(camera.x, bounds.left), bounds.right)
  camera.y = Math.min(Math.max(camera.y, bounds.top), bounds.bottom)
}

function startDrag(event: PointerEvent) {
  if (event.button !== 0) return
  canvas.value?.setPointerCapture(event.pointerId)
  const { pointerId, clientX: x, clientY: y } = event
  drag = { pointerId, startX: x, startY: y, x, y, moved: false }
  emit('select', null)
}

/** World position under the pointer. */
function pointAt(event: MouseEvent) {
  const element = canvas.value!
  const box = element.getBoundingClientRect()
  return {
    x: camera.x - element.clientWidth / 2 + event.clientX - box.left,
    y: camera.y - element.clientHeight / 2 + event.clientY - box.top,
  }
}

function armyAt({ x, y }: { x: number; y: number }) {
  // The one drawn last is on top.
  const token = [...tokens]
    .reverse()
    .find((item) => Math.hypot(item.x - x, item.y - y) <= TOKEN.width / 2)
  return token?.armyId ?? null
}

function hover(armyId: number | null) {
  if (armyId === hoveredArmyId) return
  hoveredArmyId = armyId
  canvas.value!.style.cursor = armyId === null ? '' : 'var(--cursor-pointer)'
  requestDraw()
}

function moveDrag(event: PointerEvent) {
  if (!drag) return hover(armyAt(pointAt(event)))
  if (drag.pointerId !== event.pointerId) return
  drag.moved ||=
    Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY) >
    CLICK_TOLERANCE
  if (!drag.moved) return

  camera.x -= event.clientX - drag.x
  camera.y -= event.clientY - drag.y
  drag.x = event.clientX
  drag.y = event.clientY
  clampCamera()
  requestDraw()
}

function release(event: PointerEvent) {
  if (drag?.pointerId !== event.pointerId) return
  if (!drag.moved) selectAt(event)
  drag = null
}

function selectAt(event: PointerEvent) {
  const element = canvas.value
  if (!element) return
  const point = pointAt(event)
  const { q, r } = hexAt(point.x, point.y)
  const tile = territories.get(key(q, r))
  if (!tile) return
  const center = hexCenter(q, r)
  emit('select', {
    tile,
    // On the canvas.
    x: center.x - camera.x + element.clientWidth / 2,
    y: center.y - camera.y + element.clientHeight / 2,
    armyId: armyAt(point),
  })
}

function targetAt(event: MouseEvent) {
  const { x, y } = pointAt(event)
  const { q, r } = hexAt(x, y)
  const tile = territories.get(key(q, r))
  if (tile) emit('target', tile)
}

watch(() => [props.armies, props.selectedArmyId, props.relations], requestDraw)

function endDrag() {
  drag = null
}

onMounted(async () => {
  resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(canvas.value!)

  for (const color of Object.values(RELATION_ARMY_COLORS)) {
    const token = new Image()
    token.src = `${import.meta.env.BASE_URL}images/${ARMY_IMAGES[color]}`
    token
      .decode()
      .then(() => {
        armyImages[color] = token
        if (!isUnmounted) requestDraw()
      })
      .catch(console.error)
  }

  await Promise.all(
    Object.entries(TILE_IMAGES).map(async ([look, path]) => {
      images[look] = await loadImage(path)
    }),
  )
  if (!isUnmounted) requestDraw()
})

// Call after changing a tile of the map.
defineExpose({
  redraw() {
    kingdoms = null
    requestDraw()
  },
})

onBeforeUnmount(() => {
  isUnmounted = true
  resizeObserver?.disconnect()
  cancelAnimationFrame(frame)
  window.clearTimeout(progressTimer)
})
</script>

<template>
  <canvas
    ref="canvas"
    class="world-canvas"
    @pointerdown="startDrag"
    @pointermove="moveDrag"
    @pointerleave="hover(null)"
    @pointerup="release"
    @pointercancel="endDrag"
    @lostpointercapture="endDrag"
    @contextmenu.prevent="targetAt"
  ></canvas>
</template>

<style scoped>
.world-canvas {
  display: block;
  width: 100%;
  height: 100%;
  cursor: var(--cursor-grab);
  touch-action: none;
}

.world-canvas:active {
  cursor: var(--cursor-grabbing);
}
</style>
