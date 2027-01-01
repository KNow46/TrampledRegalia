from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models import Army, Building, RecruitmentOrder, Territory


async def get_orders(session: AsyncSession, barracks_id: int) -> list[RecruitmentOrder]:
    query = (
        select(RecruitmentOrder)
        .where(col(RecruitmentOrder.barracks_id) == barracks_id)
        .order_by(col(RecruitmentOrder.position))
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())


async def get_garrison(session: AsyncSession, player_id: int, territory_id: int) -> Army | None:
    """The army standing still on the territory."""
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
    return (await session.exec(query)).first()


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
