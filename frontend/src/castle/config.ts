// Everything needed to fit the castle graphics is in this file.
// Image paths are relative to public/images/.

export const BACKGROUND = {
  image: 'castles/empty_field.jpeg',
  /** Width divided by height of the image; 1 for a square. */
  aspectRatio: 1,
  /** Point kept in the middle of the screen: 0 is the top of the image, 1 the bottom. */
  focusY: 0.58,
}

/** Where an image lies on the background, in percent of the background. */
export interface Placement {
  /** Centre of the image, from the left edge. */
  x: number
  /** Centre of the image, from the top edge. */
  y: number
  /** Width of the image; its height follows from its proportions. */
  width: number
}

/** Cloth of a flag: left (at the pole), top, width, height, in image pixels. */
export type Flag = [number, number, number, number]

interface BuildingGraphics {
  /** In ascending order. Each is used from level `from` until the next one. */
  tiers: ({ from: number; image: string; flags?: Flag[] } & Placement)[]
  /** A higher layer is drawn over a lower one. */
  layer: number
  /** Where the level badge is centred, in percent of the background. */
  label: { x: number; y: number }
}

export const BUILDINGS: Record<string, BuildingGraphics> = {
  walls: {
    tiers: [
      // levels 1-5
      {
        from: 1,
        image: 'buildings/walls/1.png',
        flags: [
          [515, 203, 35, 18],
          [130, 368, 35, 16],
          [881, 353, 36, 18],
          [511, 681, 38, 17],
          [133, 515, 18, 12],
        ],
        x: 48.6,
        y: 57.4,
        width: 57.5,
      },
      // levels 6-10
      {
        from: 6,
        image: 'buildings/walls/2.png',
        flags: [
          [520, 201, 26, 13],
          [164, 355, 29, 14],
          [852, 340, 32, 17],
          [168, 494, 30, 16],
          [513, 648, 32, 14],
        ],
        x: 48.4,
        y: 58.3,
        width: 62,
      },
      // levels 11-15
      {
        from: 11,
        image: 'buildings/walls/3.png',
        flags: [
          [514, 179, 36, 17],
          [123, 350, 38, 19],
          [885, 335, 38, 19],
          [128, 497, 38, 19],
          [509, 671, 40, 20],
        ],
        x: 49.2,
        y: 58.4,
        width: 59,
      },
    ],
    layer: 10,
    label: { x: 62, y: 72.8 },
  },
  forge: {
    tiers: [
      {
        from: 1,
        image: 'buildings/forge/1.png',
        x: 34.8,
        y: 57,
        width: 16.5,
      },
      {
        from: 6,
        image: 'buildings/forge/2.png',
        x: 34.8,
        y: 57,
        width: 16.5,
      },
      {
        from: 11,
        image: 'buildings/forge/3.png',
        x: 34.8,
        y: 57,
        width: 16.5,
      },
    ],
    layer: 20,
    label: { x: 34.5, y: 61 },
  },
  barracks: {
    tiers: [
      {
        from: 1,
        image: 'buildings/barracks/1.png',
        x: 60.5,
        y: 55.8,
        width: 23,
      },
      {
        from: 6,
        image: 'buildings/barracks/2.png',
        x: 60.5,
        y: 55.8,
        width: 23,
      },
      {
        from: 11,
        image: 'buildings/barracks/3.png',
        flags: [[224, 278, 72, 32]],
        x: 60.5,
        y: 55.8,
        width: 23,
      },
    ],
    layer: 20,
    label: { x: 60, y: 61.1 },
  },
  well: {
    tiers: [
      { from: 1, image: 'buildings/well/1.png', x: 47.3, y: 60.7, width: 19 },
      { from: 6, image: 'buildings/well/2.png', x: 47.3, y: 60.7, width: 19 },
      {
        from: 11,
        image: 'buildings/well/3.png',
        flags: [[515, 267, 62, 30]],
        x: 47.3,
        y: 60.7,
        width: 19,
      },
    ],
    // In front of the buildings, which stand further back.
    layer: 30,
    label: { x: 47.3, y: 64.5 },
  },
}

export interface Sprite extends Placement {
  type: string
  image: string
  layer: number
  level: number
  flags?: Flag[]
  label: { x: number; y: number }
}

/** What to draw for a building, or null if it is not built or has no graphics yet. */
export function buildingSprite(type: string, level: number): Sprite | null {
  const graphics = BUILDINGS[type]
  const tier = graphics?.tiers.filter(({ from }) => level >= from).pop()
  if (!graphics || !tier) return null

  const { image, flags, x, y, width } = tier
  const { layer, label } = graphics
  return { type, image, flags, x, y, width, layer, level, label }
}
