"""Game state models.

Only state lives here. Rules (costs, production, speeds, power) belong to the game config,
and logic (resources, movement, battles, recruitment) belongs to services.

Time is stored as absolute timestamps ("finishes at"), not as progress updated on every read.
"""

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, Column, Index, UniqueConstraint, event, text
from sqlalchemy.ext.mutable import MutableDict
from sqlmodel import Field, SQLModel

from app.core.security import utcnow
from app.game.territories import Terrain


class World(SQLModel, table=True):
    __tablename__ = "worlds"

    id: int | None = Field(default=None, primary_key=True)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utcnow)


class Player(SQLModel, table=True):
    """A user's profile in one world."""

    __tablename__ = "players"
    __table_args__ = (
        UniqueConstraint("user_id", "world_id"),
        UniqueConstraint("world_id", "nickname"),
        CheckConstraint(
            "wood >= 0 AND stone >= 0 AND food >= 0 AND iron >= 0 AND gold >= 0",
            name="resources_positive",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE")
    world_id: int = Field(foreign_key="worlds.id", ondelete="CASCADE", index=True)
    nickname: str = Field(max_length=50)

    # Floats keep the fractions, so no separate "production_remainder" is needed. Show them rounded down.
    wood: float = Field(default=500)
    stone: float = Field(default=500)
    food: float = Field(default=500)
    iron: float = Field(default=500)
    gold: float = Field(default=0)
    resources_updated_at: datetime = Field(default_factory=utcnow)
    # Percent of fighting power the units lose, see app/game/units.py.
    hunger: float = Field(default=0, sa_column_kwargs={"server_default": "0"})


class PlayerRelation(SQLModel, table=True):
    """What one player declares about another. No row = neutral."""

    __tablename__ = "player_relations"
    __table_args__ = (
        CheckConstraint("player_id != target_id", name="not_with_self"),
        CheckConstraint("stance IN ('ally', 'enemy')", name="known_stance"),
    )

    player_id: int = Field(foreign_key="players.id", ondelete="CASCADE", primary_key=True)
    target_id: int = Field(foreign_key="players.id", ondelete="CASCADE", primary_key=True, index=True)
    stance: str = Field(max_length=16)


class Territory(SQLModel, table=True):
    """One hex in axial coordinates."""

    __tablename__ = "territories"
    __table_args__ = (UniqueConstraint("world_id", "q", "r"),)

    id: int | None = Field(default=None, primary_key=True)
    world_id: int = Field(foreign_key="worlds.id", ondelete="CASCADE")
    owner_id: int | None = Field(default=None, foreign_key="players.id", ondelete="SET NULL", index=True)
    q: int
    r: int
    has_castle: bool = Field(default=False)
    # Validated against the game config.
    terrain: str = Field(default=Terrain.PLAIN, max_length=32, sa_column_kwargs={"server_default": Terrain.PLAIN.value})


class Building(SQLModel, table=True):
    """Castle buildings and field buildings alike; both belong to a territory."""

    __tablename__ = "buildings"
    __table_args__ = (
        UniqueConstraint("territory_id", "building_type"),
        # At most one field (external) building per hex.
        Index(
            "uq_buildings_one_external",
            "territory_id",
            unique=True,
            sqlite_where=text("is_external"),
            postgresql_where=text("is_external"),
        ),
        CheckConstraint("level >= 0", name="level_positive"),
        CheckConstraint("hp >= 0", name="hp_positive"),
    )

    id: int | None = Field(default=None, primary_key=True)
    territory_id: int = Field(foreign_key="territories.id", ondelete="CASCADE")
    building_type: str = Field(max_length=32)  # validated against the game config
    is_external: bool
    level: int = Field(default=0)
    hp: int  # set from the game config on creation
    upgrade_finishes_at: datetime | None = Field(default=None, index=True)  # new: upgrades take time


class Battle(SQLModel, table=True):
    """A fight between armies, and afterwards its report."""

    __tablename__ = "battles"

    id: int | None = Field(default=None, primary_key=True)
    world_id: int = Field(foreign_key="worlds.id", ondelete="CASCADE", index=True)
    q: int  # where it started
    r: int
    round: int = Field(default=0)  # rounds fought
    started_at: datetime = Field(default_factory=utcnow)
    next_round_at: datetime | None = Field(default=None, index=True)  # NULL once it is over
    finished_at: datetime | None = Field(default=None)
    # {"armies": [...], "rounds": [...]}, see services/battle.py. Replace it, do not change it in place.
    log: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))


class BattleParticipant(SQLModel, table=True):
    __tablename__ = "battle_participants"

    battle_id: int = Field(foreign_key="battles.id", ondelete="CASCADE", primary_key=True)
    player_id: int = Field(foreign_key="players.id", ondelete="CASCADE", primary_key=True, index=True)
    seen: bool = Field(default=False)  # whether the report was opened


class Army(SQLModel, table=True):
    """Standing: next_territory_id is NULL.
    Moving: next_territory_id and arrives_at are set.
    Stopped between hexes: next_territory_id is set, arrives_at is NULL.
    """

    __tablename__ = "armies"
    __table_args__ = (
        CheckConstraint("start_progress >= 0 AND start_progress <= 1", name="start_progress_range"),
        CheckConstraint("target_progress >= 0 AND target_progress <= 1", name="target_progress_range"),
        CheckConstraint("(departed_at IS NULL) = (arrives_at IS NULL)", name="movement_times"),
        CheckConstraint("arrives_at IS NULL OR next_territory_id IS NOT NULL", name="moving_has_destination"),
    )

    id: int | None = Field(default=None, primary_key=True)
    owner_id: int = Field(foreign_key="players.id", ondelete="CASCADE", index=True)
    territory_id: int = Field(foreign_key="territories.id", index=True)  # current hex or start of the segment
    next_territory_id: int | None = Field(default=None, foreign_key="territories.id", index=True)

    # Unit type -> amount, e.g. {"archer": 10}. MutableDict makes SQLAlchemy notice in-place changes.
    units: dict[str, int] = Field(default_factory=dict, sa_column=Column(MutableDict.as_mutable(JSON), nullable=False))

    # Current segment. The position at any moment is interpolated from these four.
    start_progress: float = Field(default=0)
    target_progress: float = Field(default=1)
    departed_at: datetime | None = Field(default=None)
    arrives_at: datetime | None = Field(default=None, index=True)

    # Set while it fights; such an army takes no orders.
    battle_id: int | None = Field(default=None, foreign_key="battles.id", ondelete="SET NULL", index=True)
    # Unit type -> damage short of a death, kept between the rounds of a battle.
    wounds: dict[str, float] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False, server_default=text("'{}'"))
    )


@event.listens_for(Army, "before_insert")
@event.listens_for(Army, "before_update")
def _validate_army_units(mapper, connection, army: Army) -> None:
    """Runs on save, so it also catches in-place changes like army.units["archer"] -= 3."""
    if not army.units:
        raise ValueError("Army must have at least one unit")
    for unit_type, amount in army.units.items():
        # type() rather than isinstance(), because bool is a subclass of int.
        if type(amount) is not int or amount <= 0:
            raise ValueError(f"Amount of {unit_type!r} must be a positive integer, got {amount!r}")


class ArmyPathStep(SQLModel, table=True):
    """Hexes still to visit after the current segment."""

    __tablename__ = "army_path_steps"
    __table_args__ = (CheckConstraint("target_progress > 0 AND target_progress <= 1", name="target_progress_range"),)

    army_id: int = Field(foreign_key="armies.id", ondelete="CASCADE", primary_key=True)
    position: int = Field(primary_key=True)
    territory_id: int = Field(foreign_key="territories.id", ondelete="CASCADE")
    target_progress: float = Field(default=1)  # below 1 = stop part of the way


class RecruitmentOrder(SQLModel, table=True):
    """A barracks queue is just its orders sorted by position; only the first one is active."""

    __tablename__ = "recruitment_orders"
    __table_args__ = (
        UniqueConstraint("barracks_id", "position"),
        CheckConstraint("remaining > 0", name="remaining_positive"),
        CheckConstraint("seconds_per_unit > 0", name="seconds_positive"),
    )

    id: int | None = Field(default=None, primary_key=True)
    barracks_id: int = Field(foreign_key="buildings.id", ondelete="CASCADE")
    position: int
    unit_type: str = Field(max_length=32)
    remaining: int
    seconds_per_unit: int  # fixed when ordered
    next_unit_at: datetime | None = Field(default=None, index=True)  # NULL while waiting in the queue
