"""Field buildings produce resources. Nothing runs in the background: the amounts are added when needed.

Call settle_production before anything that changes what a player produces, e.g. when a territory changes owner.
"""

from collections import Counter
from datetime import datetime

from sqlmodel import col, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import utcnow
from app.game.buildings import BUILDINGS, production_per_hour
from app.models import Building, Player, Territory
from app.repositories.worlds import get_player_field_buildings, get_players_with_due_field_buildings
from app.schemas.events import TerritoryChanged
from app.services import events


def _rates(buildings: list[Building], levels: dict[int, int]) -> Counter[str]:
    """Resource name -> amount per hour."""
    rates: Counter[str] = Counter()
    for building in buildings:
        if resource := BUILDINGS[building.building_type].produces:
            rates[resource] += production_per_hour(building.building_type, levels[building.id])
    return rates


async def read_production_rates(session: AsyncSession, player_id: int) -> Counter[str]:
    buildings = await get_player_field_buildings(session, player_id)
    return _rates(buildings, {building.id: building.level for building in buildings})


async def settle_production(session: AsyncSession, player_id: int) -> None:
    """Add what was produced since the last time and finish the due field upgrades. Commits."""
    player = await session.get(Player, player_id, populate_existing=True)
    since = player.resources_updated_at
    buildings = await get_player_field_buildings(session, player_id)
    levels = {building.id: building.level for building in buildings}
    now = utcnow()
    gained: Counter[str] = Counter()

    def produce(start: datetime, end: datetime) -> None:
        hours = (end - start).total_seconds() / 3600
        for resource, per_hour in _rates(buildings, levels).items():
            gained[resource] += per_hour * hours

    # An upgrade raises the production from the moment it ends, not from the moment somebody looks.
    due = sorted(
        (item for item in buildings if item.upgrade_finishes_at and item.upgrade_finishes_at <= now),
        key=lambda item: item.upgrade_finishes_at,
    )
    time = since
    for building in due:
        finished_at = max(time, building.upgrade_finishes_at)
        produce(time, finished_at)
        levels[building.id] += 1
        time = finished_at
    produce(time, now)
    finished = [(building.id, levels[building.id]) for building in due]
    changes = []
    for building in due:
        territory = await session.get(Territory, building.territory_id)
        event = TerritoryChanged(territory_id=territory.id, building_type=building.building_type)
        changes.append((territory.world_id, event))

    # Only if nobody else has added this period in the meantime, so that nothing counts twice.
    settled = await session.exec(
        update(Player)
        .where(col(Player.id) == player_id, col(Player.resources_updated_at) == since)
        .values(
            resources_updated_at=now,
            **{resource: getattr(Player, resource) + amount for resource, amount in gained.items()},
        )
    )
    if settled.rowcount == 0:
        await session.rollback()
        return
    for building_id, level in finished:
        await session.exec(
            update(Building).where(col(Building.id) == building_id).values(level=level, upgrade_finishes_at=None)
        )
    await session.commit()
    for world_id, event in changes:
        events.publish(world_id, event)


async def finish_due_constructions(session: AsyncSession) -> None:
    """Finish what is ready without waiting for the owner to look, so that everybody sees it in time."""
    for player_id in await get_players_with_due_field_buildings(session, utcnow()):
        await settle_production(session, player_id)
