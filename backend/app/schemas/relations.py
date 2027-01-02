from pydantic import BaseModel, Field

from app.game.relations import Relation, Stance


class RelationRead(BaseModel):
    """Another player who is not simply a stranger."""

    player_id: int
    nickname: str
    relation: Relation  # what counts in the game
    declared: Stance | None  # by the viewing player
    received: Stance | None  # by the other one


class RelationsRead(BaseModel):
    relations: list[RelationRead]


class DeclareRequest(BaseModel):
    nickname: str = Field(min_length=1, max_length=50)
    stance: Stance
