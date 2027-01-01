"""Rules of the buildings: what they cost, how long they take and where they can stand.

All numbers are placeholders to be balanced later.
"""

from dataclasses import dataclass

from app.game.territories import Terrain

MAX_LEVEL = 15
# Each level costs and takes this many times more than the one before.
COST_GROWTH = 1.25
TIME_GROWTH = 1.35
PRODUCTION_GROWTH = 1.2


@dataclass(frozen=True)
class BuildingRules:
    base_cost: dict[str, int]  # resource name -> amount for level 1
    base_seconds: int  # time to build level 1
    hp: int = 100
    terrains: frozenset[Terrain] | None = None  # where it can be built; None = anywhere
    produces: str | None = None  # resource name
    base_per_hour: int = 0  # production of level 1


CASTLE_BUILDINGS: dict[str, BuildingRules] = {
    "walls": BuildingRules(base_cost={"wood": 50, "stone": 100}, base_seconds=40),
    "forge": BuildingRules(base_cost={"wood": 60, "stone": 40, "iron": 60}, base_seconds=30),
    "barracks": BuildingRules(base_cost={"wood": 90, "stone": 60, "food": 40}, base_seconds=30),
    "well": BuildingRules(base_cost={"wood": 30, "stone": 50}, base_seconds=20),
}

# Production buildings in the field, one per territory.
FIELD_BUILDINGS: dict[str, BuildingRules] = {
    "sawmill": BuildingRules(base_cost={"wood": 40, "stone": 30}, base_seconds=20, produces="wood", base_per_hour=120),
    "quarry": BuildingRules(base_cost={"wood": 60, "stone": 20}, base_seconds=20, produces="stone", base_per_hour=100),
    "farm": BuildingRules(base_cost={"wood": 50, "stone": 20}, base_seconds=20, produces="food", base_per_hour=100),
    "iron_mine": BuildingRules(base_cost={"wood": 80, "stone": 60}, base_seconds=30, produces="iron", base_per_hour=80),
    "gold_mine": BuildingRules(
        base_cost={"wood": 120, "stone": 100, "iron": 60},
        base_seconds=40,
        terrains=frozenset({Terrain.GOLD}),
        produces="gold",
        base_per_hour=30,
    ),
}

BUILDINGS = CASTLE_BUILDINGS | FIELD_BUILDINGS


def field_building_types(terrain: str) -> list[str]:
    """The field buildings that can stand on this kind of territory."""
    return [name for name, rules in FIELD_BUILDINGS.items() if rules.terrains is None or terrain in rules.terrains]


def upgrade_cost(building_type: str, level: int) -> dict[str, int]:
    """Cost of building or upgrading to `level`."""
    factor = COST_GROWTH ** (level - 1)
    return {name: round(amount * factor) for name, amount in BUILDINGS[building_type].base_cost.items()}


def upgrade_seconds(building_type: str, level: int) -> int:
    return round(BUILDINGS[building_type].base_seconds * TIME_GROWTH ** (level - 1))


def production_per_hour(building_type: str, level: int) -> int:
    """0 for a building that is not built yet or produces nothing."""
    if level < 1:
        return 0
    return round(BUILDINGS[building_type].base_per_hour * PRODUCTION_GROWTH ** (level - 1))
