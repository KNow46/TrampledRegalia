// Every image covers a whole hex and comes in several versions, so that the map
// does not repeat one picture: name.webp, name_2.webp, name_3.webp...

interface Look {
  /** Path relative to public/images/, without the extension. */
  path: string
  versions: number
}

/** By terrain, building type, or 'castle'. */
const LOOKS: Record<string, Look> = {
  plain: { path: 'territories/territory_empty', versions: 20 },
  gold: { path: 'territories/territory_with_gold', versions: 3 },
  castle: { path: 'territories/territory_with_castle', versions: 3 },
  sawmill: { path: 'buildings/external/sawmill', versions: 3 },
  quarry: { path: 'buildings/external/quarry', versions: 3 },
  farm: { path: 'buildings/external/farm', versions: 3 },
  iron_mine: { path: 'buildings/external/iron_mine', versions: 3 },
  gold_mine: { path: 'buildings/external/gold_mine', versions: 3 },
}

const keyOf = (look: string, version: number) =>
  version ? `${look}_${version + 1}` : look

export const TILE_IMAGES: Record<string, string> = Object.fromEntries(
  Object.entries(LOOKS).flatMap(([look, { path, versions }]) =>
    Array.from({ length: versions }, (_, version) => [
      keyOf(look, version),
      `${keyOf(path, version)}.webp`,
    ]),
  ),
)

/** The key in TILE_IMAGES for a tile. Looks random, but a tile keeps its picture. */
export function tileKey(look: string, q: number, r: number): string {
  let hash = Math.imul(q, 374761393) ^ Math.imul(r, 668265263)
  hash = Math.imul(hash ^ (hash >>> 13), 1274126177)
  const versions = LOOKS[look]?.versions ?? 1
  return keyOf(look, ((hash ^ (hash >>> 16)) >>> 0) % versions)
}
