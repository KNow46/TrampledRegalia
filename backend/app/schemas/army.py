from typing import Annotated

from pydantic import BaseModel, Field

from app.game.units import MAX_ORDER_AMOUNT


class UnitRead(BaseModel):
    """A kind of unit that can be recruited."""

    unit_type: str
    cost: dict[str, int]
    seconds: int
    upkeep: int  # food per hour
    march_seconds: int  # time to cross one hex
    hp: int
    damage: int
    range: str
    defense_bonus: int
    damage_against: dict[str, int]  # unit type -> percent
    damage_from: dict[str, int]


class OrderRead(BaseModel):
    id: int
    unit_type: str
    remaining: int
    seconds_per_unit: int
    next_unit_in: int | None  # seconds; None while waiting in the queue


class ArmyRead(BaseModel):
    """The units in a castle and those being trained."""

    units: dict[str, int]
    queue: list[OrderRead]
    unit_types: list[UnitRead]


class RecruitRequest(BaseModel):
    unit_type: str
    amount: int = Field(ge=1, le=MAX_ORDER_AMOUNT)


class MapArmyRead(BaseModel):
    """An army on the map.

    Standing: next_territory_id is None. Marching: arrives_in is set.
    Stopped between two hexes: next_territory_id is set and arrives_in is None.
    """

    id: int
    own: bool
    owner_id: int
    owner: str  # nickname
    size: int  # number of units
    units: dict[str, int]  # empty for other players' armies: what they are made of is not known
    territory_id: int
    next_territory_id: int | None
    progress: float  # from territory_id to next_territory_id, 0 to 1
    arrives_in: float | None  # seconds to next_territory_id
    path: list[int]  # territory ids after next_territory_id; only of own armies
    seconds_per_hex: int
    fighting: bool  # in a battle; takes no orders


class ArmiesRead(BaseModel):
    """All armies in a world, as far as the player may know them."""

    armies: list[MapArmyRead]


class MoveRequest(BaseModel):
    territory_id: int


class SplitRequest(BaseModel):
    units: dict[str, Annotated[int, Field(ge=1)]] = Field(min_length=1)
