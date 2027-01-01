"""Rules of the castle buildings: what they cost and how long they take.

All numbers are placeholders to be balanced later.
"""

from dataclasses import dataclass

MAX_LEVEL = 15
# Each level costs and takes this many times more than the one before.
COST_GROWTH = 1.25
TIME_GROWTH = 1.35


@dataclass(frozen=True)
class BuildingRules:
    base_cost: dict[str, int]  # resource name -> amount for level 1
    base_seconds: int  # time to build level 1
    hp: int = 100


CASTLE_BUILDINGS: dict[str, BuildingRules] = {
    "walls": BuildingRules(base_cost={"wood": 50, "stone": 100}, base_seconds=40),
    "forge": BuildingRules(base_cost={"wood": 60, "stone": 40, "iron": 60}, base_seconds=30),
    "barracks": BuildingRules(base_cost={"wood": 90, "stone": 60, "food": 40}, base_seconds=30),
    "well": BuildingRules(base_cost={"wood": 30, "stone": 50}, base_seconds=20),
}


def upgrade_cost(building_type: str, level: int) -> dict[str, int]:
    """Cost of building or upgrading to `level`."""
    factor = COST_GROWTH ** (level - 1)
    return {name: round(amount * factor) for name, amount in CASTLE_BUILDINGS[building_type].base_cost.items()}


def upgrade_seconds(building_type: str, level: int) -> int:
    return round(CASTLE_BUILDINGS[building_type].base_seconds * TIME_GROWTH ** (level - 1))
