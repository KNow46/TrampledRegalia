<script setup lang="ts">
import { onBeforeUnmount, onMounted, useTemplateRef } from 'vue'

import type { Flag } from '@/castle/config'

// A building image whose flags wave. The flags are part of the picture, so only
// their rectangles are redrawn, column by column, shifted up and down.
const props = defineProps<{ src: string; flags: Flag[] }>()
const canvas = useTemplateRef('canvas')

const image = new Image()
let frame = 0

function drawFlags(context: CanvasRenderingContext2D, time: number) {
  props.flags.forEach(([x, y, width, height], index) => {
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
        image,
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

onMounted(() => {
  image.onload = () => {
    const element = canvas.value
    const context = element?.getContext('2d')
    if (!element || !context) return

    element.width = image.naturalWidth
    element.height = image.naturalHeight
    context.drawImage(image, 0, 0)
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

    const animate = (time: number) => {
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
