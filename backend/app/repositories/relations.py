from sqlmodel import col, or_, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models import Player, PlayerRelation


async def get_declarations(session: AsyncSession, player_id: int) -> list[PlayerRelation]:
    """Those made by the player and those made about them."""
    query = (
        select(PlayerRelation)
        .where(or_(col(PlayerRelation.player_id) == player_id, col(PlayerRelation.target_id) == player_id))
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())


async def get_player_by_nickname(session: AsyncSession, world_id: int, nickname: str) -> Player | None:
    query = select(Player).where(col(Player.world_id) == world_id, col(Player.nickname) == nickname)
    return (await session.exec(query)).first()


async def get_nicknames(session: AsyncSession, player_ids: set[int]) -> dict[int, str]:
    query = select(Player.id, Player.nickname).where(col(Player.id).in_(player_ids))
    return dict((await session.exec(query)).all())
