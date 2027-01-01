from datetime import timedelta
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import utcnow
from app.game.buildings import CASTLE_BUILDINGS, MAX_LEVEL, upgrade_cost, upgrade_seconds
from app.models import Building, Player
from app.repositories.worlds import get_internal_buildings
from app.schemas.world import BuildingRead, CastleRead, UpgradeRead


async def _finish_due_upgrades(session: AsyncSession, territory_id: int) -> None:
    """Upgrades are finished when somebody looks. One statement, so none is counted twice."""
    await session.exec(
        update(Building)
        .where(col(Building.territory_id) == territory_id, col(Building.upgrade_finishes_at) <= utcnow())
        .values(level=col(Building.level) + 1, upgrade_finishes_at=None)
    )
    await session.commit()


async def read_castle_state(session: AsyncSession, territory_id: int) -> CastleRead:
    await _finish_due_upgrades(session, territory_id)
    built = {building.building_type: building for building in await get_internal_buildings(session, territory_id)}
    now = utcnow()

    buildings = []
    for building_type in CASTLE_BUILDINGS:
        building = built.get(building_type)
        level = building.level if building else 0
        finishes_at = building.upgrade_finishes_at if building else None
        upgrade = None
        if level < MAX_LEVEL:
            upgrade = UpgradeRead(
                cost=upgrade_cost(building_type, level + 1),
                duration_seconds=upgrade_seconds(building_type, level + 1),
                # Seconds rather than a time, so that the player's clock does not matter.
                remaining_seconds=max(0, ceil((finishes_at - now).total_seconds())) if finishes_at else None,
            )
        buildings.append(BuildingRead(building_type=building_type, level=level, max_level=MAX_LEVEL, upgrade=upgrade))
    return CastleRead(buildings=buildings)


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


async def start_upgrade(session: AsyncSession, player_id: int, territory_id: int, building_type: str) -> None:
    """Pay for the next level and start building it."""
    if building_type not in CASTLE_BUILDINGS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Building not found")

    await _finish_due_upgrades(session, territory_id)
    buildings = await get_internal_buildings(session, territory_id)
    building = next((item for item in buildings if item.building_type == building_type), None)
    level = building.level if building else 0
    if building and building.upgrade_finishes_at:
        raise _conflict("Upgrade already in progress")
    if level >= MAX_LEVEL:
        raise _conflict("Building is at the maximum level")

    # The conditions are part of the updates, so two requests at once cannot spend
    # the same resources or start the same upgrade twice.
    cost = upgrade_cost(building_type, level + 1)
    paid = await session.exec(
        update(Player)
        .where(col(Player.id) == player_id, *(getattr(Player, name) >= amount for name, amount in cost.items()))
        .values({name: getattr(Player, name) - amount for name, amount in cost.items()})
    )
    if paid.rowcount == 0:
        await session.rollback()
        raise _conflict("Not enough resources")

    finishes_at = utcnow() + timedelta(seconds=upgrade_seconds(building_type, level + 1))
    if building is None:
        session.add(
            Building(
                territory_id=territory_id,
                building_type=building_type,
                is_external=False,
                hp=CASTLE_BUILDINGS[building_type].hp,
                upgrade_finishes_at=finishes_at,
            )
        )
    else:
        started = await session.exec(
            update(Building)
            .where(
                col(Building.id) == building.id,
                col(Building.level) == level,
                col(Building.upgrade_finishes_at).is_(None),
            )
            .values(upgrade_finishes_at=finishes_at)
        )
        if started.rowcount == 0:
            await session.rollback()
            raise _conflict("Upgrade already in progress")
    try:
        await session.commit()
    except IntegrityError:  # the same new building was started a moment ago
        await session.rollback()
        raise _conflict("Upgrade already in progress") from None
