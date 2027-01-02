from pydantic import BaseModel, ConfigDict


class WorldRead(BaseModel):
    """A world the current user plays in."""

    id: int
    nickname: str


class ConstructionRead(BaseModel):
    """A field building being built or upgraded."""

    building_type: str
    duration_seconds: int
    remaining_seconds: int


class TerritoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    q: int
    r: int
    owner_id: int | None
    has_castle: bool
    terrain: str
    building_type: str | None = None  # the field building, once it is built
    construction: ConstructionRead | None = None  # only on the player's own territories


class WorldMapRead(BaseModel):
    player_id: int
    players: dict[int, str]  # id -> nickname, of everybody in the world
    territories: list[TerritoryRead]


class UpgradeRead(BaseModel):
    """The next level of a building."""

    cost: dict[str, int]
    duration_seconds: int
    remaining_seconds: int | None  # None until it is started


class ProductionRead(BaseModel):
    resource: str
    per_hour: int  # at the current level
    next_per_hour: int | None  # None at the maximum level


class TrainingSpeedRead(BaseModel):
    """How much faster units are recruited, in percent."""

    percent: int  # at the current level
    next_percent: int | None  # None at the maximum level


class BuildingRead(BaseModel):
    building_type: str
    level: int  # 0 = not built
    max_level: int
    production: ProductionRead | None = None  # None if it produces nothing
    training_speed: TrainingSpeedRead | None = None  # only the barracks
    upgrade: UpgradeRead | None  # None at the maximum level


class BuildingsRead(BaseModel):
    """Buildings of a castle, or of the field of a territory."""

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
    hunger: int  # percent of fighting power lost by every unit
