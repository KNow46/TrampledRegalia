from datetime import timedelta
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import utcnow
from app.game.buildings import (
    BUILDINGS,
    CASTLE_BUILDINGS,
    FIELD_BUILDINGS,
    MAX_LEVEL,
    field_building_types,
    production_per_hour,
    upgrade_cost,
    upgrade_seconds,
)
from app.game.units import RECRUITING_BUILDING, training_speed
from app.models import Building, Player, Territory
from app.repositories.worlds import get_buildings
from app.schemas.world import BuildingRead, BuildingsRead, ProductionRead, TrainingSpeedRead, UpgradeRead
from app.services.production import settle_production


async def _finish_due_upgrades(session: AsyncSession, territory_id: int) -> None:
    """Castle upgrades are finished when somebody looks. One statement, so none is counted twice.

    Field buildings are finished by settle_production.
    """
    await session.exec(
        update(Building)
        .where(
            col(Building.territory_id) == territory_id,
            col(Building.is_external).is_(False),
            col(Building.upgrade_finishes_at) <= utcnow(),
        )
        .values(level=col(Building.level) + 1, upgrade_finishes_at=None)
    )
    await session.commit()


def _describe(building_types: list[str], built: dict[str, Building]) -> BuildingsRead:
    now = utcnow()
    buildings = []
    for building_type in building_types:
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
        production = None
        if resource := BUILDINGS[building_type].produces:
            production = ProductionRead(
                resource=resource,
                per_hour=production_per_hour(building_type, level),
                next_per_hour=production_per_hour(building_type, level + 1) if level < MAX_LEVEL else None,
            )
        speed = None
        if building_type == RECRUITING_BUILDING:
            speed = TrainingSpeedRead(
                percent=training_speed(level),
                next_percent=training_speed(level + 1) if level < MAX_LEVEL else None,
            )
        buildings.append(
            BuildingRead(
                building_type=building_type,
                level=level,
                max_level=MAX_LEVEL,
                production=production,
                training_speed=speed,
                upgrade=upgrade,
            )
        )
    return BuildingsRead(buildings=buildings)


async def read_castle_state(session: AsyncSession, territory_id: int) -> BuildingsRead:
    await _finish_due_upgrades(session, territory_id)
    built = await get_buildings(session, territory_id, is_external=False)
    return _describe(list(CASTLE_BUILDINGS), {building.building_type: building for building in built})


async def read_field_state(session: AsyncSession, player_id: int, territory: Territory) -> BuildingsRead:
    """The building in the field, or everything that could be built there."""
    # Read before the commit below, which expires the object.
    territory_id, terrain = territory.id, territory.terrain
    await settle_production(session, player_id)
    built = {building.building_type: building for building in await get_buildings(session, territory_id, True)}
    return _describe(list(built) or field_building_types(terrain), built)


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


async def start_upgrade(
    session: AsyncSession, player_id: int, territory_id: int, building_type: str, is_external: bool
) -> None:
    """Pay for the next level and start building it. External buildings are the ones in the field."""
    if building_type not in (FIELD_BUILDINGS if is_external else CASTLE_BUILDINGS):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Building not found")

    # Also brings the resources up to date before paying with them.
    await settle_production(session, player_id)
    await _finish_due_upgrades(session, territory_id)
    buildings = await get_buildings(session, territory_id, is_external)
    if is_external:
        territory = await session.get(Territory, territory_id)
        if building_type not in field_building_types(territory.terrain):
            raise _conflict("This building cannot be built on this territory")
        if any(item.building_type != building_type for item in buildings):
            raise _conflict("This territory already has a building")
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
                is_external=is_external,
                hp=BUILDINGS[building_type].hp,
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
