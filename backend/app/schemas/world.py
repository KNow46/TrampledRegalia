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


class BuildingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    building_type: str
    level: int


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
