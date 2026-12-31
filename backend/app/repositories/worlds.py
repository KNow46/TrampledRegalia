from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models import Player, Territory, World


async def get_players_in_active_worlds(session: AsyncSession, user_id: int) -> list[Player]:
    query = (
        select(Player)
        .join(World, col(Player.world_id) == col(World.id))
        .where(col(Player.user_id) == user_id, col(World.is_active))
        .order_by(col(Player.world_id))
    )
    return list((await session.exec(query)).all())


async def get_territories(session: AsyncSession, world_id: int) -> list[Territory]:
    query = select(Territory).where(col(Territory.world_id) == world_id)
    return list((await session.exec(query)).all())
