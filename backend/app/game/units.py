"""Rules of the army units: what they cost, how long they train and how they fight.

All numbers are placeholders to be balanced later.
"""

from dataclasses import dataclass, field
from enum import StrEnum

RECRUITING_BUILDING = "barracks"
MAX_ORDER_AMOUNT = 100
MAX_QUEUE_LENGTH = 5
# Each level of the barracks above the first trains this much faster, in percent.
TRAINING_SPEED_PER_LEVEL = 10
# Hunger is the percent of fighting power every unit loses. It grows while there is no food to eat.
MAX_HUNGER = 70
HUNGER_PER_HOUR = 10
HUNGER_RECOVERY_PER_HOUR = 30


class Range(StrEnum):
    MELEE = "melee"
    MEDIUM = "medium"  # archers
    LONG = "long"  # siege engines


@dataclass(frozen=True)
class UnitRules:
    cost: dict[str, int]  # resource name -> amount for one unit
    seconds: int  # training time of one unit
    upkeep: int  # food eaten per hour by one unit
    march_seconds: int  # time to cross one hex
    hp: int
    damage: int
    range: Range
    defense_bonus: int  # percent
    # Unit type -> percent more (positive) or less (negative) damage dealt to it.
    damage_against: dict[str, int] = field(default_factory=dict)


UNITS: dict[str, UnitRules] = {
    "swordsman": UnitRules(
        cost={"iron": 40},
        upkeep=4,
        march_seconds=15,
        seconds=20,
        hp=120,
        damage=16,
        range=Range.MELEE,
        defense_bonus=20,
        damage_against={"spearman": 25, "ram": 25},
    ),
    "spearman": UnitRules(
        cost={"wood": 30},
        upkeep=3,
        march_seconds=15,
        seconds=15,
        hp=90,
        damage=12,
        range=Range.MELEE,
        defense_bonus=30,
        damage_against={"knight": 75, "swordsman": -25},
    ),
    "archer": UnitRules(
        cost={"wood": 50},
        upkeep=3,
        march_seconds=15,
        seconds=18,
        hp=60,
        damage=14,
        range=Range.MEDIUM,
        defense_bonus=5,
        damage_against={"spearman": 30, "knight": -25, "ram": -75, "catapult": -50},
    ),
    "knight": UnitRules(
        cost={"iron": 70},
        upkeep=8,
        march_seconds=10,
        seconds=40,
        hp=160,
        damage=24,
        range=Range.MELEE,
        defense_bonus=10,
        damage_against={"archer": 50, "ballista": 40, "catapult": 50, "spearman": -40},
    ),
    "ballista": UnitRules(
        cost={"wood": 120, "iron": 60},
        upkeep=6,
        march_seconds=25,
        seconds=45,
        hp=80,
        damage=30,
        range=Range.LONG,
        defense_bonus=0,
        damage_against={"knight": 40, "ram": 25},
    ),
    "catapult": UnitRules(
        cost={"wood": 200, "stone": 100, "iron": 50},
        upkeep=8,
        march_seconds=30,
        seconds=60,
        hp=100,
        damage=45,
        range=Range.LONG,
        defense_bonus=0,
        damage_against={"ram": 50, "ballista": 25, "archer": -30, "knight": -50},
    ),
    # Made for walls and gates: it stands right at them, and is poor against people.
    "ram": UnitRules(
        cost={"wood": 180, "iron": 40},
        upkeep=6,
        march_seconds=30,
        seconds=50,
        hp=250,
        damage=35,
        range=Range.MELEE,
        defense_bonus=40,
        damage_against={"swordsman": -50, "spearman": -50, "archer": -60, "knight": -50},
    ),
}


def damage_from(unit_type: str) -> dict[str, int]:
    """Attacker -> percent more or less damage this unit takes from it. The other side of damage_against."""
    return {
        attacker: rules.damage_against[unit_type]
        for attacker, rules in UNITS.items()
        if unit_type in rules.damage_against
    }


def training_speed(barracks_level: int) -> int:
    """How much faster than at level 1, in percent."""
    return TRAINING_SPEED_PER_LEVEL * max(0, barracks_level - 1)


def training_seconds(unit_type: str, barracks_level: int) -> int:
    return max(1, round(UNITS[unit_type].seconds * 100 / (100 + training_speed(barracks_level))))


def march_seconds(units: dict[str, int]) -> int:
    """Per hex. An army is as fast as its slowest unit."""
    # Unknown types (see services/production.py) do not slow anybody down.
    return max((UNITS[unit_type].march_seconds for unit_type in units if unit_type in UNITS), default=1)
