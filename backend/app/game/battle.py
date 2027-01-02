"""How armies fight. Only rules, no database.

A battle has two sides and goes in rounds. Everybody in a round strikes at once: losses of a round do not weaken it.
"""

from collections import defaultdict
from dataclasses import dataclass, field

from app.game.units import UNITS, Range

# How close two armies have to be to fight; neighbouring hexes are 1 apart.
TOUCH_DISTANCE = 0.3
ROUND_SECONDS = 10

# Who attacks in the first and the second round; the last entry is repeated until the end.
PHASES: tuple[frozenset[Range], ...] = (
    frozenset({Range.LONG}),
    frozenset({Range.LONG, Range.MEDIUM}),
    frozenset({Range.LONG, Range.MEDIUM, Range.MELEE}),
)
# Only the first of these that the enemy still has is attacked.
TARGET_ORDER = (Range.MELEE, Range.MEDIUM, Range.LONG)


def attackers_in(round_number: int) -> frozenset[Range]:
    """`round_number` counts from 1."""
    return PHASES[min(round_number, len(PHASES)) - 1]


@dataclass
class Fighter:
    """One army in a battle."""

    army_id: int
    player_id: int
    side: int  # 0 or 1; everybody on the other side is attacked
    units: dict[str, int]
    wounds: dict[str, float] = field(default_factory=dict)  # damage a unit type has taken short of a death
    hunger: float = 0  # percent of fighting power lost


@dataclass
class Attack:
    """What one player's units of a type did to another player's units of a type in one round."""

    player_id: int
    unit_type: str
    count: int
    target_id: int
    target_type: str
    damage: float
    bonus: int  # percent


@dataclass
class RoundResult:
    attacks: list[Attack]
    losses: dict[int, dict[str, int]]  # army id -> unit type -> killed
    wounds: dict[int, dict[str, float]]  # army id -> what carries over


def fight_round(fighters: list[Fighter], round_number: int) -> RoundResult:
    """Unknown unit types neither fight nor get hurt."""
    attackers = attackers_in(round_number)
    damage: defaultdict[tuple[int, str], float] = defaultdict(float)  # (army id, unit type)
    attacks: dict[tuple[int, str, int, str], Attack] = {}

    for fighter in fighters:
        enemies = [
            (other, unit_type, amount)
            for other in fighters
            if other.side != fighter.side
            for unit_type, amount in other.units.items()
            if unit_type in UNITS and amount > 0
        ]
        rank = next((rank for rank in TARGET_ORDER if any(UNITS[item[1]].range == rank for item in enemies)), None)
        targets = [item for item in enemies if UNITS[item[1]].range == rank]
        total = sum(amount for _, _, amount in targets)

        for unit_type, count in fighter.units.items():
            rules = UNITS.get(unit_type)
            if rules is None or rules.range not in attackers or count <= 0 or not total:
                continue
            strength = rules.damage * count * (1 - fighter.hunger / 100)
            # Units of one type are counted together, also when they are in several armies.
            seen: set[tuple[int, str]] = set()
            for other, target_type, amount in targets:
                bonus = rules.damage_against.get(target_type, 0)
                dealt = strength * amount / total * (1 + bonus / 100)
                damage[other.army_id, target_type] += dealt
                key = (fighter.player_id, unit_type, other.player_id, target_type)
                attack = attacks.setdefault(key, Attack(*key[:2], 0, *key[2:], 0, bonus))
                attack.damage += dealt
                if key[2:] not in seen:
                    attack.count += count
                    seen.add(key[2:])

    losses: dict[int, dict[str, int]] = {}
    wounds: dict[int, dict[str, float]] = {}
    for fighter in fighters:
        wounds[fighter.army_id] = dict(fighter.wounds)
        for unit_type, amount in fighter.units.items():
            if (fighter.army_id, unit_type) not in damage:
                continue
            hp = UNITS[unit_type].hp
            taken = fighter.wounds.get(unit_type, 0) + damage[fighter.army_id, unit_type]
            # The small number makes up for fractions like three thirds not adding up to one.
            killed = min(amount, int((taken + 1e-6) // hp))
            if killed:
                losses.setdefault(fighter.army_id, {})[unit_type] = killed
            if killed < amount:
                wounds[fighter.army_id][unit_type] = max(0.0, taken - killed * hp)
            else:
                wounds[fighter.army_id].pop(unit_type, None)
    return RoundResult(list(attacks.values()), losses, wounds)
