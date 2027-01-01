import { BACKGROUND, type Sprite } from '@/castle/config'

// Buildings overlap with their transparent margins, so the pointer is tested
// against the drawn pixels rather than the image boxes.

/** Enough detail for a pointer, and small to keep in memory. */
const SIZE = 256
/** Pixels fainter than this (soft shadows) do not count as the building. */
const MIN_ALPHA = 128

const masks = new Map<string, ImageData>()

export function loadHitMask(url: string) {
  if (masks.has(url)) return
  const image = new Image()
  image.onload = () => {
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = SIZE
    const context = canvas.getContext('2d', { willReadFrequently: true })
    if (!context) return
    context.drawImage(image, 0, 0, SIZE, SIZE)
    masks.set(url, context.getImageData(0, 0, SIZE, SIZE))
  }
  image.src = url
}

/**
 * The topmost building drawn at a point given in percent of the background.
 * Building images are square.
 */
export function spriteAt(
  sprites: (Sprite & { url: string })[],
  x: number,
  y: number,
) {
  return [...sprites]
    .sort((a, b) => b.layer - a.layer)
    .find((sprite) => {
      const height = sprite.width * BACKGROUND.aspectRatio
      const column = Math.floor(((x - sprite.x) / sprite.width + 0.5) * SIZE)
      const row = Math.floor(((y - sprite.y) / height + 0.5) * SIZE)
      if (column < 0 || column >= SIZE || row < 0 || row >= SIZE) return false
      const alpha = masks.get(sprite.url)?.data[(row * SIZE + column) * 4 + 3]
      return (alpha ?? 0) >= MIN_ALPHA
    })
}
