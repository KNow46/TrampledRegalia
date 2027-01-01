"""What happens to a player over time: production, food eaten by the army, training and hunger.

Nothing runs in the background for this: it is caught up with when needed.
Call settle_player before anything that changes what a player produces or eats,
e.g. when a territory changes owner or units die.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlmodel import col, delete, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import utcnow
from app.game.buildings import BUILDINGS, production_per_hour
from app.game.units import HUNGER_PER_HOUR, HUNGER_RECOVERY_PER_HOUR, MAX_HUNGER, UNITS
from app.models import Army, Building, Player, RecruitmentOrder, Territory
from app.repositories.army import get_armies, get_garrison, get_player_orders
from app.repositories.worlds import get_player_field_buildings, get_players_with_due_field_buildings
from app.schemas.events import ArmiesChanged, TerritoryChanged
from app.services import events


def _rates(buildings: list[Building], levels: dict[int, int]) -> Counter[str]:
    """Resource name -> amount produced per hour."""
    rates: Counter[str] = Counter()
    for building in buildings:
        if resource := BUILDINGS[building.building_type].produces:
            rates[resource] += production_per_hour(building.building_type, levels[building.id])
    return rates


def _upkeep(units: dict[str, int]) -> int:
    """Food eaten per hour."""
    # An unknown type, e.g. mistyped in the admin panel, must not break the player's resources.
    return sum(UNITS[unit_type].upkeep * amount for unit_type, amount in units.items() if unit_type in UNITS)


def _units_of(armies: list[Army]) -> Counter[str]:
    units: Counter[str] = Counter()
    for army in armies:
        units.update(army.units)
    return units


async def read_production_rates(session: AsyncSession, player_id: int) -> Counter[str]:
    """Resource name -> change per hour. Food can be negative."""
    buildings = await get_player_field_buildings(session, player_id)
    rates = _rates(buildings, {building.id: building.level for building in buildings})
    rates["food"] -= _upkeep(_units_of(await get_armies(session, player_id)))
    return rates


def _eat(food: float, hunger: float, per_hour: float, hours: float) -> tuple[float, float]:
    """Food and hunger after `hours` in which food changes by `per_hour`."""
    fed_hours = hours if per_hour >= 0 else min(hours, food / -per_hour)
    food = max(0.0, food + per_hour * hours)
    hunger = max(0.0, hunger - HUNGER_RECOVERY_PER_HOUR * fed_hours)
    hunger = min(float(MAX_HUNGER), hunger + HUNGER_PER_HOUR * (hours - fed_hours))
    return food, hunger


@dataclass
class _Training:
    """What happened to one recruitment order."""

    order: RecruitmentOrder
    trained: list[datetime]  # when each unit was ready
    next_unit_at: datetime  # of the first unit still to train


def _train(orders: list[RecruitmentOrder], now: datetime) -> list[_Training]:
    """The queue of one barracks up to `now`. Only orders that changed are returned."""
    changes = []
    previous_end = None  # when the order before was finished
    for order in orders:
        step = timedelta(seconds=order.seconds_per_unit)
        first = order.next_unit_at if previous_end is None else previous_end + step
        if first is None:
            break
        done = 0 if first > now else min(order.remaining, 1 + (now - first) // step)
        if done or previous_end is not None:
            changes.append(_Training(order, [first + step * i for i in range(done)], first + step * done))
        if done < order.remaining:
            break
        previous_end = first + step * (done - 1)
    return changes


async def settle_player(session: AsyncSession, player_id: int) -> None:
    """Add what was produced, take what was eaten, finish due field upgrades and training. Commits."""
    player = await session.get(Player, player_id, populate_existing=True)
    world_id = player.world_id
    since, food_before = player.resources_updated_at, player.food
    food, hunger = player.food, player.hunger
    buildings = await get_player_field_buildings(session, player_id)
    levels = {building.id: building.level for building in buildings}
    units = _units_of(await get_armies(session, player_id))
    now = utcnow()

    queues: dict[int, list[RecruitmentOrder]] = {}
    castles: dict[int, int] = {}  # barracks id -> territory id
    for order, territory_id in await get_player_orders(session, player_id):
        queues.setdefault(order.barracks_id, []).append(order)
        castles[order.barracks_id] = territory_id
    training = [change for orders in queues.values() for change in _train(orders, now)]

    # Everything that changes the rates, in the order it happened.
    due = [item for item in buildings if item.upgrade_finishes_at and item.upgrade_finishes_at <= now]
    changes = [(item.upgrade_finishes_at, item.id, None) for item in due]
    changes += [(at, None, change.order.unit_type) for change in training for at in change.trained]
    gained: Counter[str] = Counter()
    time = since

    def pass_until(end: datetime) -> None:
        nonlocal food, hunger, time
        hours = (end - time).total_seconds() / 3600
        rates = _rates(buildings, levels)
        food, hunger = _eat(food, hunger, rates.pop("food", 0) - _upkeep(units), hours)
        for resource, per_hour in rates.items():
            gained[resource] += per_hour * hours
        time = end

    for at, building_id, unit_type in sorted(changes, key=lambda change: change[0]):
        pass_until(max(time, at))
        if building_id is None:
            units[unit_type] += 1
        else:
            levels[building_id] += 1
    pass_until(now)

    finished = [(building.id, levels[building.id]) for building in due]
    published = []
    for building in due:
        territory = await session.get(Territory, building.territory_id)
        event = TerritoryChanged(territory_id=territory.id, building_type=building.building_type)
        published.append((territory.world_id, event))

    # Only if nobody else has added this period in the meantime, so that nothing counts twice.
    settled = await session.exec(
        update(Player)
        .where(col(Player.id) == player_id, col(Player.resources_updated_at) == since)
        .values(
            resources_updated_at=now,
            hunger=hunger,
            # A difference, so that something paid for a moment ago is not given back.
            food=func.max(0, col(Player.food) + (food - food_before)),
            **{resource: getattr(Player, resource) + amount for resource, amount in gained.items()},
        )
        .execution_options(synchronize_session=False)
    )
    if settled.rowcount == 0:
        await session.rollback()
        return
    for building_id, level in finished:
        await session.exec(
            update(Building).where(col(Building.id) == building_id).values(level=level, upgrade_finishes_at=None)
        )

    trained: dict[int, Counter[str]] = {}  # territory id -> units
    for change in training:
        order = change.order
        unchanged = (col(RecruitmentOrder.id) == order.id, col(RecruitmentOrder.remaining) == order.remaining)
        left = order.remaining - len(change.trained)
        if left:
            statement = (
                update(RecruitmentOrder)
                .where(*unchanged)
                .values(remaining=left, next_unit_at=change.next_unit_at)
                .execution_options(synchronize_session=False)
            )
        else:
            statement = delete(RecruitmentOrder).where(*unchanged)
        if (await session.exec(statement)).rowcount == 0:  # cancelled a moment ago
            await session.rollback()
            return
        if change.trained:
            trained.setdefault(castles[order.barracks_id], Counter())[order.unit_type] += len(change.trained)
    for territory_id, new_units in trained.items():
        garrison = await get_garrison(session, player_id, territory_id)
        if garrison is None:
            garrison = Army(owner_id=player_id, territory_id=territory_id, units=dict(new_units))
        else:
            for unit_type, amount in new_units.items():
                garrison.units[unit_type] = garrison.units.get(unit_type, 0) + amount
        session.add(garrison)

    await session.commit()
    for world_id_of_building, event in published:
        events.publish(world_id_of_building, event)
    if trained:
        events.publish(world_id, ArmiesChanged())


async def finish_due_constructions(session: AsyncSession) -> None:
    """Finish what is ready without waiting for the owner to look, so that everybody sees it in time."""
    for player_id in await get_players_with_due_field_buildings(session, utcnow()):
        await settle_player(session, player_id)
