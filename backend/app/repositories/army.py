from datetime import datetime

from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models import Army, ArmyPathStep, Building, Player, RecruitmentOrder, Territory


async def get_orders(session: AsyncSession, barracks_id: int) -> list[RecruitmentOrder]:
    query = (
        select(RecruitmentOrder)
        .where(col(RecruitmentOrder.barracks_id) == barracks_id)
        .order_by(col(RecruitmentOrder.position))
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())


async def get_garrisons(session: AsyncSession, player_id: int, territory_id: int) -> list[Army]:
    """The armies standing still on the territory, the oldest first."""
    query = (
        select(Army)
        .where(
            col(Army.owner_id) == player_id,
            col(Army.territory_id) == territory_id,
            col(Army.next_territory_id).is_(None),
        )
        .order_by(col(Army.id))
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())


async def get_garrison(session: AsyncSession, player_id: int, territory_id: int) -> Army | None:
    """The one that newly trained units join."""
    armies = await get_garrisons(session, player_id, territory_id)
    return armies[0] if armies else None


async def get_armies(session: AsyncSession, player_id: int) -> list[Army]:
    query = select(Army).where(col(Army.owner_id) == player_id).execution_options(populate_existing=True)
    return list((await session.exec(query)).all())


async def get_player_orders(session: AsyncSession, player_id: int) -> list[tuple[RecruitmentOrder, int]]:
    """The orders in all of the player's castles, each with its territory id."""
    query = (
        select(RecruitmentOrder, Building.territory_id)
        .join(Building, col(RecruitmentOrder.barracks_id) == col(Building.id))
        .join(Territory, col(Building.territory_id) == col(Territory.id))
        .where(col(Territory.owner_id) == player_id)
        .order_by(col(RecruitmentOrder.barracks_id), col(RecruitmentOrder.position))
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())


async def get_path_steps(session: AsyncSession, army_id: int) -> list[ArmyPathStep]:
    query = (
        select(ArmyPathStep)
        .where(col(ArmyPathStep.army_id) == army_id)
        .order_by(col(ArmyPathStep.position))
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())


async def get_players_with_due_marches(session: AsyncSession, now: datetime) -> list[tuple[int, int]]:
    """(player id, world id) of everybody whose army has reached the next hex."""
    query = (
        select(Player.id, Player.world_id)
        .join(Army, col(Army.owner_id) == col(Player.id))
        .where(col(Army.arrives_at) <= now)
        .distinct()
    )
    return list((await session.exec(query)).all())


async def get_world_armies(session: AsyncSession, world_id: int) -> list[tuple[Army, str]]:
    """All armies in the world, each with the nickname of its owner."""
    query = (
        select(Army, Player.nickname)
        .join(Player, col(Army.owner_id) == col(Player.id))
        .where(col(Player.world_id) == world_id)
        .order_by(col(Army.id))
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())
