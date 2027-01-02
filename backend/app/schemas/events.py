"""Events sent live to the players of a world.

To add one: a class here, events.publish(...) where it happens, and in the frontend
(services/worldEvents.ts) its type and a handler.
"""

from typing import Literal

from pydantic import BaseModel

from app.schemas.world import ConstructionRead


class WorldEvent(BaseModel):
    type: str  # tells the client what it got; each event fixes its own


class TerritoryChanged(WorldEvent):
    type: Literal["territory_changed"] = "territory_changed"
    territory_id: int
    building_type: str | None


class ConstructionStarted(WorldEvent, ConstructionRead):
    """Private: only for the player who is building."""

    type: Literal["construction_started"] = "construction_started"
    territory_id: int


class ArmiesChanged(WorldEvent):
    """Armies have appeared, moved, split or merged; the client reads them again.

    Says nothing more, as not everybody may know everything about every army.
    """

    type: Literal["armies_changed"] = "armies_changed"


class RelationsChanged(WorldEvent):
    """Private: only for the two players concerned; the client reads the relations again."""

    type: Literal["relations_changed"] = "relations_changed"


class BattleEnded(WorldEvent):
    """Private: a new report is there for those who took part."""

    type: Literal["battle_ended"] = "battle_ended"
