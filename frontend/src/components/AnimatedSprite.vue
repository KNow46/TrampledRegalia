<script setup lang="ts">
import { onBeforeUnmount, onMounted, useTemplateRef } from 'vue'

import type { Fire, Rect, Smoke } from '@/castle/config'

// A building image with moving parts. Flags are cut into columns that are
// shifted up and down. The painted smoke is erased and replaced by rising puffs.
// Fire is drawn over the painted flames: a flickering glow and rising tongues.
const props = defineProps<{
  src: string
  flags?: Rect[]
  smoke?: Smoke
  fires?: Fire[]
}>()
const canvas = useTemplateRef('canvas')

const image = new Image()
// The image without the painted smoke.
const base = document.createElement('canvas')
let frame = 0

const PUFFS = 9
/** Time a puff takes from the chimney until it is gone, in milliseconds. */
const PUFF_LIFE = 4500

function drawFlags(context: CanvasRenderingContext2D, time: number) {
  props.flags?.forEach(([x, y, width, height], index) => {
    const swing = height * 0.18
    const top = y - swing
    const tall = height + 2 * swing
    for (let column = 0; column < width; column++) {
      // The pole side stands still and the free end moves the most.
      const shift =
        swing *
        (column / width) *
        Math.sin((column / width) * 7 - time / 160 + index * 2)
      context.clearRect(x + column, top, 1, tall)
      context.drawImage(
        base,
        x + column,
        top - shift,
        1,
        tall,
        x + column,
        top,
        1,
        tall,
      )
    }
  })
}

function drawSmoke(context: CanvasRenderingContext2D, time: number) {
  if (!props.smoke) return

  props.smoke.chimneys.forEach(([left, top, size], chimney) => {
    for (let puff = 0; puff < PUFFS; puff++) {
      // 0 when the puff leaves the chimney, 1 when it has vanished.
      const age = (time / PUFF_LIFE + puff / PUFFS + chimney * 0.37) % 1
      const sway = Math.sin(age * 9 + puff * 2) * 9 * age
      const centreX = left + (110 * age * age + sway) * size
      const centreY = top - 170 * age * size
      const radius = (13 + 30 * age) * size
      const opacity = 0.9 * Math.min(1, age * 8) * (1 - age)

      const gradient = context.createRadialGradient(
        centreX,
        centreY,
        0,
        centreX,
        centreY,
        radius,
      )
      gradient.addColorStop(0, `rgb(205 200 192 / ${opacity})`)
      gradient.addColorStop(0.6, `rgb(175 170 164 / ${opacity * 0.7})`)
      gradient.addColorStop(1, 'rgb(175 170 164 / 0%)')
      context.fillStyle = gradient
      context.beginPath()
      context.arc(centreX, centreY, radius, 0, 2 * Math.PI)
      context.fill()
    }
  })
}

function glow(
  context: CanvasRenderingContext2D,
  x: number,
  y: number,
  radius: number,
  color: string,
  opacity: number,
) {
  const gradient = context.createRadialGradient(x, y, 0, x, y, radius)
  gradient.addColorStop(0, `rgb(${color} / ${opacity})`)
  gradient.addColorStop(1, `rgb(${color} / 0%)`)
  context.fillStyle = gradient
  context.fillRect(x - radius, y - radius, 2 * radius, 2 * radius)
}

function drawFires(context: CanvasRenderingContext2D, time: number) {
  context.save()
  // Light adds up, as it does with real flames.
  context.globalCompositeOperation = 'lighter'
  props.fires?.forEach(([x, y, size], fire) => {
    // Sines of unrelated speeds look random enough for a flicker.
    const flicker =
      0.5 +
      0.25 * Math.sin(time / 140 + fire * 3) +
      0.25 * Math.sin(time / 230 + fire * 5)
    glow(
      context,
      x,
      y - size / 2,
      size * (1.1 + 0.2 * flicker),
      '255 130 30',
      0.08 + 0.08 * flicker,
    )

    for (let tongue = 0; tongue < 6; tongue++) {
      const age = (time / 900 + tongue / 6 + fire * 0.31) % 1
      const sway = Math.sin(time / 180 + tongue * 2.4) * size * 0.12
      glow(
        context,
        x + sway * age + ((tongue % 3) - 1) * size * 0.18 * (1 - age),
        y - size * 0.9 * age,
        size * 0.28 * (1 - age * 0.7),
        age < 0.4 ? '255 215 90' : '255 110 20',
        0.45 * (1 - age),
      )
    }
  })
  context.restore()
}

onMounted(() => {
  image.onload = () => {
    const element = canvas.value
    const context = element?.getContext('2d')
    const baseContext = base.getContext('2d')
    if (!element || !context || !baseContext) return

    element.width = base.width = image.naturalWidth
    element.height = base.height = image.naturalHeight
    baseContext.drawImage(image, 0, 0)

    // Without animation the picture stays as painted.
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      context.drawImage(image, 0, 0)
      return
    }
    if (props.smoke) baseContext.clearRect(...props.smoke.painted)
    context.drawImage(base, 0, 0)

    const animate = (time: number) => {
      // Smoke and fire change what is under them, so start every frame anew.
      context.clearRect(0, 0, element.width, element.height)
      context.drawImage(base, 0, 0)
      drawSmoke(context, time)
      drawFires(context, time)
      drawFlags(context, time)
      frame = requestAnimationFrame(animate)
    }
    frame = requestAnimationFrame(animate)
  }
  image.src = props.src
})

onBeforeUnmount(() => {
  image.onload = null
  cancelAnimationFrame(frame)
})
</script>

<template>
  <canvas ref="canvas" role="img"></canvas>
</template>
