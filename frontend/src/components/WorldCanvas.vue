<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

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
  type TerritoryRelation,
  territoryRelation,
} from '@/map/ownership'
import type { Territory, WorldMap } from '@/services/worlds'

const props = defineProps<{ map: WorldMap }>()

// Position of the selected tile's centre on the canvas, for placing a menu.
const emit = defineEmits<{
  select: [selection: { tile: Territory; x: number; y: number } | null]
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

const images: { empty?: ImageBitmap; castle?: ImageBitmap } = {}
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

async function loadImage(name: string) {
  const image = new Image()
  image.src = `${import.meta.env.BASE_URL}images/territories/${name}.png`
  await image.decode()
  // Scaled down once: sharper and much cheaper than scaling the full image every frame.
  return createImageBitmap(image, {
    resizeWidth: HEX_WIDTH * 2,
    resizeHeight: Math.round(HEX_HEIGHT * 2),
    resizeQuality: 'high',
  })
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

  const highlighted: { tile: Territory; relation: TerritoryRelation }[] = []

  forEachVisibleHex(
    { left, top, right: left + width, bottom: top + height },
    (q, r) => {
      const tile = territories.get(key(q, r))
      if (!tile) return
      const relation = territoryRelation(tile, props.map.player_id)
      if (relation) highlighted.push({ tile, relation })
      const image = tile.has_castle ? images.castle : images.empty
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
  for (const { tile, relation } of highlighted) {
    drawHighlight(context, tile, RELATION_COLORS[relation])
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

function moveDrag(event: PointerEvent) {
  if (drag?.pointerId !== event.pointerId) return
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
  const box = element.getBoundingClientRect()
  // World position of the canvas's top left corner.
  const left = camera.x - element.clientWidth / 2
  const top = camera.y - element.clientHeight / 2

  const { q, r } = hexAt(
    left + event.clientX - box.left,
    top + event.clientY - box.top,
  )
  const tile = territories.get(key(q, r))
  if (!tile) return
  const center = hexCenter(q, r)
  emit('select', { tile, x: center.x - left, y: center.y - top })
}

function endDrag() {
  drag = null
}

onMounted(async () => {
  resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(canvas.value!)

  const [empty, castle] = await Promise.all([
    loadImage('territory_empty'),
    loadImage('territory_with_castle'),
  ])
  if (isUnmounted) return
  images.empty = empty
  images.castle = castle
  requestDraw()
})

onBeforeUnmount(() => {
  isUnmounted = true
  resizeObserver?.disconnect()
  cancelAnimationFrame(frame)
})
</script>

<template>
  <canvas
    ref="canvas"
    class="world-canvas"
    @pointerdown="startDrag"
    @pointermove="moveDrag"
    @pointerup="release"
    @pointercancel="endDrag"
    @lostpointercapture="endDrag"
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
