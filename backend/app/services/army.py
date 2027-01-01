"""Recruitment. The training itself is caught up with in services/production.py."""

from collections import Counter
from datetime import timedelta
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, delete, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import utcnow
from app.game.units import MAX_QUEUE_LENGTH, RECRUITING_BUILDING, UNITS, damage_from, training_seconds
from app.models import Building, Player, RecruitmentOrder
from app.repositories.army import get_garrisons, get_orders
from app.repositories.worlds import get_buildings
from app.schemas.army import ArmyRead, OrderRead, UnitRead
from app.services.production import settle_player


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


async def _get_barracks(session: AsyncSession, territory_id: int) -> Building | None:
    buildings = await get_buildings(session, territory_id, is_external=False)
    return next((item for item in buildings if item.building_type == RECRUITING_BUILDING), None)


def _level(barracks: Building | None) -> int:
    """Also counts a finished upgrade that is not saved yet."""
    if barracks is None:
        return 0
    finished = barracks.upgrade_finishes_at is not None and barracks.upgrade_finishes_at <= utcnow()
    return barracks.level + finished


async def read_army_state(session: AsyncSession, player_id: int, territory_id: int) -> ArmyRead:
    await settle_player(session, player_id)
    barracks = await _get_barracks(session, territory_id)
    orders = await get_orders(session, barracks.id) if barracks else []
    level = _level(barracks)
    units: Counter[str] = Counter()
    for army in await get_garrisons(session, player_id, territory_id):
        units.update(army.units)
    now = utcnow()
    return ArmyRead(
        units=dict(units),
        queue=[
            OrderRead(
                id=order.id,
                unit_type=order.unit_type,
                remaining=order.remaining,
                seconds_per_unit=order.seconds_per_unit,
                next_unit_in=(max(0, ceil((order.next_unit_at - now).total_seconds())) if order.next_unit_at else None),
            )
            for order in orders
        ],
        unit_types=[
            UnitRead(
                unit_type=unit_type,
                cost=rules.cost,
                seconds=training_seconds(unit_type, level),
                upkeep=rules.upkeep,
                march_seconds=rules.march_seconds,
                hp=rules.hp,
                damage=rules.damage,
                range=rules.range,
                defense_bonus=rules.defense_bonus,
                damage_against=rules.damage_against,
                damage_from=damage_from(unit_type),
            )
            for unit_type, rules in UNITS.items()
        ],
    )


async def recruit(session: AsyncSession, player_id: int, territory_id: int, unit_type: str, amount: int) -> None:
    """Pay for the units and put them at the end of the queue."""
    rules = UNITS.get(unit_type)
    if rules is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit not found")

    # Bring the resources and the queue up to date first.
    await settle_player(session, player_id)
    barracks = await _get_barracks(session, territory_id)
    level = _level(barracks)
    if level < 1:
        raise _conflict("Build the barracks first")
    barracks_id = barracks.id
    seconds = training_seconds(unit_type, level)

    cost = {name: price * amount for name, price in rules.cost.items()}
    paid = await session.exec(
        update(Player)
        .where(col(Player.id) == player_id, *(getattr(Player, name) >= price for name, price in cost.items()))
        .values({name: getattr(Player, name) - price for name, price in cost.items()})
    )
    if paid.rowcount == 0:
        await session.rollback()
        raise _conflict("Not enough resources")

    # Read after paying: from here on nobody else can change the queue.
    orders = await get_orders(session, barracks_id)
    if len(orders) >= MAX_QUEUE_LENGTH:
        await session.rollback()
        raise _conflict("The recruitment queue is full")
    session.add(
        RecruitmentOrder(
            barracks_id=barracks_id,
            position=orders[-1].position + 1 if orders else 0,
            unit_type=unit_type,
            remaining=amount,
            seconds_per_unit=seconds,  # a later upgrade of the barracks does not change it
            next_unit_at=None if orders else utcnow() + timedelta(seconds=seconds),
        )
    )
    try:
        await session.commit()
    except IntegrityError:  # another order took the same place a moment ago
        await session.rollback()
        raise _conflict("The recruitment queue has just changed, try again") from None


async def cancel_order(session: AsyncSession, player_id: int, territory_id: int, order_id: int) -> None:
    """Take an order off the queue and give back the price of the units not trained yet."""
    await settle_player(session, player_id)
    barracks = await _get_barracks(session, territory_id)
    barracks_id = barracks.id if barracks else None
    orders = await get_orders(session, barracks_id) if barracks else []
    order = next((item for item in orders if item.id == order_id), None)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    was_first = order.position == orders[0].position
    unit_type, remaining = order.unit_type, order.remaining

    # Fails if units have been counted or the order cancelled a moment ago, so nothing is refunded twice.
    deleted = await session.exec(
        delete(RecruitmentOrder).where(
            col(RecruitmentOrder.id) == order_id, col(RecruitmentOrder.remaining) == remaining
        )
    )
    if deleted.rowcount == 0:
        await session.rollback()
        raise _conflict("The recruitment queue has just changed, try again")
    refund = {name: price * remaining for name, price in UNITS[unit_type].cost.items()}
    await session.exec(
        update(Player)
        .where(col(Player.id) == player_id)
        .values({name: getattr(Player, name) + amount for name, amount in refund.items()})
    )
    # The next in line starts now.
    if was_first and (left := await get_orders(session, barracks_id)):
        left[0].next_unit_at = utcnow() + timedelta(seconds=left[0].seconds_per_unit)
        session.add(left[0])
    await session.commit()
