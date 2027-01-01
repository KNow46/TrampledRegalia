// Every image covers a whole hex. Paths are relative to public/images/.

export const FIELD_BUILDING_IMAGES: Record<string, string> = {
  sawmill: 'buildings/external/sawmill.png',
  quarry: 'buildings/external/quarry.png',
  farm: 'buildings/external/farm.png',
  iron_mine: 'buildings/external/iron_mine.png',
  gold_mine: 'buildings/external/gold_mine.png',
}

export const TILE_IMAGES: Record<string, string> = {
  plain: 'territories/territory_empty.png',
  gold: 'territories/territory_with_gold.png',
  castle: 'territories/territory_with_castle.png',
  ...FIELD_BUILDING_IMAGES,
}
