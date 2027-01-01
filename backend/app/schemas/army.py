from pydantic import BaseModel, Field

from app.game.units import MAX_ORDER_AMOUNT


class UnitRead(BaseModel):
    """A kind of unit that can be recruited."""

    unit_type: str
    cost: dict[str, int]
    seconds: int
    upkeep: int  # food per hour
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
