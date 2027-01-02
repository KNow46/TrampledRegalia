"""How two players stand towards each other. Only rules, no database."""

from collections.abc import Iterable
from enum import StrEnum


class Stance(StrEnum):
    """What one side declares about the other."""

    ALLY = "ally"
    ENEMY = "enemy"


class Relation(StrEnum):
    """How the other side stands to the viewing player."""

    OWN = "own"
    ALLY = "ally"
    NEUTRAL = "neutral"
    ENEMY = "enemy"


def mutual_relation(declared: str | None, received: str | None) -> Relation:
    """One side is enough to be enemies; an alliance needs both. Also meant for tribes."""
    if Stance.ENEMY in (declared, received):
        return Relation.ENEMY
    if declared == received == Stance.ALLY:
        return Relation.ALLY
    return Relation.NEUTRAL


def resolve_relation(layers: Iterable[Relation]) -> Relation:
    """`layers` go from the most important one; the first that is not neutral decides."""
    return next((relation for relation in layers if relation != Relation.NEUTRAL), Relation.NEUTRAL)
