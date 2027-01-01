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

/** Left, top, width, height, in image pixels. */
export type Rect = [number, number, number, number]

export interface Smoke {
  /** The smoke painted in the image, which is erased. */
  painted: Rect
  /** Mouth of each chimney and the size of its smoke, 1 being the normal one. */
  chimneys: [x: number, y: number, size: number][]
}

/** Middle of the bottom of a flame and its height, in image pixels. */
export type Fire = [x: number, y: number, size: number]

/** Moving parts of a building image. */
interface Effects {
  /** Cloth of each flag; the left edge is at the pole. */
  flags?: Rect[]
  smoke?: Smoke
  fires?: Fire[]
}

interface BuildingGraphics {
  /** In ascending order. Each is used from level `from` until the next one. */
  tiers: ({ from: number; image: string } & Effects & Placement)[]
  /** A higher layer is drawn over a lower one. */
  layer: number
  /** Where the level badge is centred, in percent of the background. */
  label: { x: number; y: number }
  /** Where the build icon stands while there is no building. */
  site: { x: number; y: number }
}

const FORGE_SMOKE: Rect = [570, 70, 280, 220]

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
        fires: [
          [280, 379, 18],
          [329, 358, 18],
          [705, 762, 18],
          [714, 753, 18],
          [785, 723, 18],
          [806, 718, 18],
        ],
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
    site: { x: 62, y: 69 },
  },
  forge: {
    tiers: [
      {
        from: 1,
        image: 'buildings/forge/1.png',
        fires: [[588, 578, 40]],
        smoke: { painted: FORGE_SMOKE, chimneys: [[620, 292, 1.6]] },
        x: 34.8,
        y: 57,
        width: 16.5,
      },
      {
        from: 6,
        image: 'buildings/forge/2.png',
        fires: [[588, 578, 40]],
        smoke: { painted: FORGE_SMOKE, chimneys: [[620, 292, 1.6]] },
        x: 34.8,
        y: 57,
        width: 16.5,
      },
      {
        from: 11,
        image: 'buildings/forge/3.png',
        fires: [[588, 578, 40]],
        smoke: {
          painted: FORGE_SMOKE,
          chimneys: [
            [620, 292, 1.6],
            [705, 298, 1.1],
          ],
        },
        x: 34.8,
        y: 57,
        width: 16.5,
      },
    ],
    layer: 20,
    label: { x: 34.5, y: 61 },
    site: { x: 34.8, y: 57 },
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
    site: { x: 60.5, y: 56 },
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
    site: { x: 47.3, y: 60.5 },
  },
}

export interface Sprite extends Placement, Effects {
  type: string
  image: string
  layer: number
  level: number
  label: { x: number; y: number }
}

/** What to draw for a building, or null if it is not built or has no graphics yet. */
export function buildingSprite(type: string, level: number): Sprite | null {
  const graphics = BUILDINGS[type]
  const tier = graphics?.tiers.filter(({ from }) => level >= from).pop()
  if (!graphics || !tier) return null

  const { image, flags, smoke, fires, x, y, width } = tier
  const { layer, label } = graphics
  return { type, image, flags, smoke, fires, x, y, width, layer, level, label }
}
