from pydantic import BaseModel, ConfigDict


class WorldRead(BaseModel):
    """A world the current user plays in."""

    id: int
    nickname: str


class TerritoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    q: int
    r: int
    owner_id: int | None
    has_castle: bool


class WorldMapRead(BaseModel):
    player_id: int
    territories: list[TerritoryRead]


class UpgradeRead(BaseModel):
    """The next level of a building."""

    cost: dict[str, int]
    duration_seconds: int
    remaining_seconds: int | None  # None until it is started


class BuildingRead(BaseModel):
    building_type: str
    level: int  # 0 = not built
    max_level: int
    upgrade: UpgradeRead | None  # None at the maximum level


class CastleRead(BaseModel):
    buildings: list[BuildingRead]


class ResourceRead(BaseModel):
    amount: int
    per_hour: int


class ResourcesRead(BaseModel):
    wood: ResourceRead
    stone: ResourceRead
    food: ResourceRead
    iron: ResourceRead
    gold: ResourceRead
