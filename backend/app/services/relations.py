"""Relations between players.

A relation is put together from layers, each saying how some players stand to the viewing one.
So far there is only the personal layer. Tribes are to be another one: add its function to LAYERS.
Everything that needs to know who is a friend or a foe asks get_relations.
"""

from collections.abc import Awaitable, Callable

from fastapi import HTTPException, status
from sqlmodel.ext.asyncio.session import AsyncSession

from app.game.relations import Relation, Stance, mutual_relation, resolve_relation
from app.models import PlayerRelation
from app.repositories.relations import get_declarations, get_nicknames, get_player_by_nickname
from app.schemas.events import RelationsChanged
from app.schemas.relations import RelationRead, RelationsRead
from app.services import events

# (session, player id) -> other player id -> relation; players left out are neutral.
Layer = Callable[[AsyncSession, int], Awaitable[dict[int, Relation]]]


async def _declarations(session: AsyncSession, player_id: int) -> tuple[dict[int, str], dict[int, str]]:
    """What the player declared and what was declared about them, both by the other player's id."""
    rows = await get_declarations(session, player_id)
    declared = {row.target_id: row.stance for row in rows if row.player_id == player_id}
    received = {row.player_id: row.stance for row in rows if row.target_id == player_id}
    return declared, received


async def _personal_layer(session: AsyncSession, player_id: int) -> dict[int, Relation]:
    declared, received = await _declarations(session, player_id)
    return {other: mutual_relation(declared.get(other), received.get(other)) for other in declared.keys() | received}


LAYERS: tuple[Layer, ...] = (_personal_layer,)  # the most important first


async def get_relations(session: AsyncSession, player_id: int) -> dict[int, Relation]:
    """Other player id -> relation, neutral ones left out."""
    layers = [await layer(session, player_id) for layer in LAYERS]
    relations = {
        other: resolve_relation(layer.get(other, Relation.NEUTRAL) for layer in layers)
        for other in set().union(*layers)
    }
    return {other: relation for other, relation in relations.items() if relation != Relation.NEUTRAL}


async def read_relations(session: AsyncSession, player_id: int) -> RelationsRead:
    relations = await get_relations(session, player_id)
    declared, received = await _declarations(session, player_id)
    nicknames = await get_nicknames(session, relations.keys() | declared.keys() | received.keys())
    return RelationsRead(
        relations=[
            RelationRead(
                player_id=other,
                nickname=nickname,
                relation=relations.get(other, Relation.NEUTRAL),
                declared=declared.get(other),
                received=received.get(other),
            )
            for other, nickname in sorted(nicknames.items(), key=lambda item: item[1].casefold())
        ]
    )


def _changed(world_id: int, player_id: int, other_id: int) -> None:
    events.publish(world_id, RelationsChanged(), player_ids=[player_id, other_id])


async def declare(session: AsyncSession, player: tuple[int, int], nickname: str, stance: Stance) -> None:
    player_id, world_id = player
    other = await get_player_by_nickname(session, world_id, nickname.strip())
    if other is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player not found")
    other_id = other.id
    if other_id == player_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That is you")
    await session.merge(PlayerRelation(player_id=player_id, target_id=other_id, stance=stance))
    await session.commit()
    _changed(world_id, player_id, other_id)


async def withdraw(session: AsyncSession, player: tuple[int, int], other_id: int) -> None:
    """Take back the player's own declaration; the other one's stays."""
    player_id, world_id = player
    row = await session.get(PlayerRelation, (player_id, other_id))
    if row is None:
        return
    await session.delete(row)
    await session.commit()
    _changed(world_id, player_id, other_id)
