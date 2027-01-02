from datetime import datetime

from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models import Building, Player, Territory, World


async def get_players_in_active_worlds(session: AsyncSession, user_id: int) -> list[Player]:
    query = (
        select(Player)
        .join(World, col(Player.world_id) == col(World.id))
        .where(col(Player.user_id) == user_id, col(World.is_active))
        .order_by(col(Player.world_id))
    )
    return list((await session.exec(query)).all())


async def get_world_nicknames(session: AsyncSession, world_id: int) -> dict[int, str]:
    query = select(Player.id, Player.nickname).where(col(Player.world_id) == world_id)
    return dict((await session.exec(query)).all())


async def get_territories(session: AsyncSession, world_id: int) -> list[Territory]:
    query = select(Territory).where(col(Territory.world_id) == world_id)
    return list((await session.exec(query)).all())


async def get_buildings(session: AsyncSession, territory_id: int, is_external: bool) -> list[Building]:
    query = (
        select(Building)
        .where(col(Building.territory_id) == territory_id, col(Building.is_external).is_(is_external))
        .order_by(col(Building.id))
    )
    return list((await session.exec(query)).all())


async def get_field_buildings(session: AsyncSession, world_id: int) -> dict[int, Building]:
    """Territory id -> the building in its field."""
    query = (
        select(Building)
        .join(Territory, col(Building.territory_id) == col(Territory.id))
        .where(col(Territory.world_id) == world_id, col(Building.is_external))
    )
    return {building.territory_id: building for building in (await session.exec(query)).all()}


async def get_player_field_buildings(session: AsyncSession, player_id: int) -> list[Building]:
    query = (
        select(Building)
        .join(Territory, col(Building.territory_id) == col(Territory.id))
        .where(col(Territory.owner_id) == player_id, col(Building.is_external))
        # The levels may have been changed by a statement that bypassed the loaded objects.
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())


async def get_players_with_due_field_buildings(session: AsyncSession, now: datetime) -> list[int]:
    query = (
        select(Territory.owner_id)
        .join(Building, col(Building.territory_id) == col(Territory.id))
        .where(
            col(Building.is_external), col(Building.upgrade_finishes_at) <= now, col(Territory.owner_id).is_not(None)
        )
        .distinct()
    )
    return list((await session.exec(query)).all())
