"""Armies on the map: marching, stopping, splitting and merging.

Marches are caught up with when needed, like the production. Every change of the armies first
writes to the player's row: until the commit nobody else can change them.
"""

from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlmodel import col, delete, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import utcnow
from app.game.hexes import find_path
from app.game.units import march_seconds
from app.models import Army, ArmyPathStep, Player
from app.repositories.army import get_armies, get_path_steps, get_players_with_due_marches, get_world_armies
from app.repositories.worlds import get_territories
from app.schemas.army import ArmiesRead, MapArmyRead
from app.schemas.events import ArmiesChanged
from app.services import events


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _start_segment(army: Army, departed_at: datetime) -> None:
    seconds = (army.target_progress - army.start_progress) * march_seconds(army.units)
    army.departed_at = departed_at
    army.arrives_at = departed_at + timedelta(seconds=seconds)


def _halt(army: Army, territory_id: int) -> None:
    """Stand on a hex."""
    army.territory_id = territory_id
    army.next_territory_id = None
    army.start_progress = 0
    army.departed_at = army.arrives_at = None


def army_progress(army: Army, now: datetime) -> float:
    """How far it is between territory_id and next_territory_id, from 0 to 1."""
    if army.next_territory_id is None:
        return 0
    if army.arrives_at is None:
        return army.start_progress
    done = (now - army.departed_at) / (army.arrives_at - army.departed_at)
    return army.start_progress + (army.target_progress - army.start_progress) * min(1, max(0, done))


async def _clear_path(session: AsyncSession, army_id: int) -> None:
    await session.exec(delete(ArmyPathStep).where(col(ArmyPathStep.army_id) == army_id))


async def _lock_and_advance(session: AsyncSession, player_id: int) -> tuple[dict[int, Army], bool]:
    """The player's armies by id, where they are now, and whether any of them has reached a hex. No commit."""
    await session.commit()
    await session.exec(update(Player).where(col(Player.id) == player_id).values(hunger=col(Player.hunger)))
    armies = {army.id: army for army in await get_armies(session, player_id)}
    now = utcnow()
    advanced = False
    for army in armies.values():
        if army.arrives_at is None or army.arrives_at > now:
            continue
        advanced = True
        steps = await get_path_steps(session, army.id)
        while army.arrives_at is not None and army.arrives_at <= now:
            if not steps:
                _halt(army, army.next_territory_id)
                break
            step = steps.pop(0)
            army.territory_id, army.next_territory_id = army.next_territory_id, step.territory_id
            army.start_progress, army.target_progress = 0, step.target_progress
            # From when it arrived, not from now, so that looking late does not slow it down.
            _start_segment(army, army.arrives_at)
            await session.delete(step)
        session.add(army)
    return armies, advanced


async def halt_where_it_is(session: AsyncSession, army: Army, now: datetime) -> None:
    """End a march, possibly between two hexes. No commit."""
    progress = army_progress(army, now)
    await _clear_path(session, army.id)
    if progress == 0:
        _halt(army, army.territory_id)
    elif progress >= 1:
        _halt(army, army.next_territory_id)
    else:
        army.start_progress = progress
        army.departed_at = army.arrives_at = None
    session.add(army)


def _own(armies: dict[int, Army], army_id: int) -> Army:
    army = armies.get(army_id)
    if army is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Army not found")
    if army.battle_id is not None:
        raise _conflict("The army is fighting")
    return army


def _standing(armies: dict[int, Army], army_id: int) -> Army:
    army = _own(armies, army_id)
    if army.next_territory_id is not None:
        raise _conflict("The army is on the march")
    return army


async def _commit(session: AsyncSession, world_id: int) -> None:
    await session.commit()
    events.publish(world_id, ArmiesChanged())


async def move_army(session: AsyncSession, player: tuple[int, int], army_id: int, destination_id: int) -> None:
    """Send an army to a territory, also one that is already marching or has stopped on the way."""
    player_id, world_id = player
    territories = await get_territories(session, world_id)
    hex_of = {territory.id: (territory.q, territory.r) for territory in territories}
    id_of = {hex_: territory_id for territory_id, hex_ in hex_of.items()}
    if destination_id not in hex_of:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Territory not found")

    armies, _ = await _lock_and_advance(session, player_id)
    army = _own(armies, army_id)
    progress = army_progress(army, utcnow())

    def way_from(territory_id: int) -> list[int] | None:
        path = find_path(hex_of[territory_id], hex_of[destination_id], id_of.keys())
        return None if path is None else [id_of[hex_] for hex_ in path]

    # Between two hexes it can go on to the next one, or turn back; whichever is shorter.
    ways = []  # (hexes to cross, from, towards, progress, hexes after that)
    if progress == 0:
        if (path := way_from(army.territory_id)) is not None:
            ways.append((len(path), army.territory_id, path[0] if path else None, 0, path[1:]))
    else:
        here, ahead = army.territory_id, army.next_territory_id
        if (path := way_from(ahead)) is not None:
            ways.append((1 - progress + len(path), here, ahead, progress, path))
        if (path := way_from(here)) is not None:
            ways.append((progress + len(path), ahead, here, 1 - progress, path))
    if not ways:
        raise _conflict("There is no way there")
    _, start_id, next_id, start_progress, rest = min(ways, key=lambda way: way[0])

    await _clear_path(session, army.id)
    if next_id is None:
        _halt(army, start_id)
    else:
        army.territory_id, army.next_territory_id = start_id, next_id
        army.start_progress, army.target_progress = start_progress, 1
        _start_segment(army, utcnow())
        session.add_all(
            ArmyPathStep(army_id=army.id, position=position, territory_id=territory_id)
            for position, territory_id in enumerate(rest)
        )
    session.add(army)
    await _commit(session, player[1])


async def stop_army(session: AsyncSession, player: tuple[int, int], army_id: int) -> None:
    armies, _ = await _lock_and_advance(session, player[0])
    await halt_where_it_is(session, _own(armies, army_id), utcnow())
    await _commit(session, player[1])


async def split_army(session: AsyncSession, player: tuple[int, int], army_id: int, units: dict[str, int]) -> None:
    """Take some units out into a new army on the same hex."""
    armies, _ = await _lock_and_advance(session, player[0])
    army = _standing(armies, army_id)
    if any(amount > army.units.get(unit_type, 0) for unit_type, amount in units.items()):
        raise _conflict("Not enough units")
    left = {unit_type: amount - units.get(unit_type, 0) for unit_type, amount in army.units.items()}
    left = {unit_type: amount for unit_type, amount in left.items() if amount}
    if not left:
        raise _conflict("At least one unit has to stay")
    army.units = left
    session.add_all([army, Army(owner_id=army.owner_id, territory_id=army.territory_id, units=dict(units))])
    await _commit(session, player[1])


async def merge_armies(session: AsyncSession, player: tuple[int, int], army_id: int) -> None:
    """Join all the armies standing on the same hex into this one."""
    armies, _ = await _lock_and_advance(session, player[0])
    army = _standing(armies, army_id)
    others = [
        other
        for other in armies.values()
        if other.id != army.id
        and other.battle_id is None
        and other.next_territory_id is None
        and other.territory_id == army.territory_id
    ]
    for other in others:
        for unit_type, amount in other.units.items():
            army.units[unit_type] = army.units.get(unit_type, 0) + amount
        await session.delete(other)
    session.add(army)
    await _commit(session, player[1])


async def read_armies(session: AsyncSession, player: tuple[int, int]) -> ArmiesRead:
    player_id, world_id = player
    _, advanced = await _lock_and_advance(session, player_id)
    now = utcnow()
    result = []
    for army, nickname in await get_world_armies(session, world_id):
        own = army.owner_id == player_id
        moving = army.arrives_at is not None
        steps = await get_path_steps(session, army.id) if own and moving else []
        result.append(
            MapArmyRead(
                id=army.id,
                own=own,
                owner_id=army.owner_id,
                owner=nickname,
                size=sum(army.units.values()),
                units=dict(army.units) if own else {},
                territory_id=army.territory_id,
                next_territory_id=army.next_territory_id,
                progress=army_progress(army, now),
                arrives_in=max(0, (army.arrives_at - now).total_seconds()) if moving else None,
                path=[step.territory_id for step in steps],
                seconds_per_hex=march_seconds(army.units),
                fighting=army.battle_id is not None,
            )
        )
    await session.commit()
    # Only when something happened: the event makes the clients read again.
    if advanced:
        events.publish(world_id, ArmiesChanged())
    return ArmiesRead(armies=result)


async def finish_due_marches(session: AsyncSession) -> None:
    """Move on the armies that have reached a hex, and tell everybody."""
    for player_id, world_id in await get_players_with_due_marches(session, utcnow()):
        _, advanced = await _lock_and_advance(session, player_id)
        if advanced:
            await _commit(session, world_id)
        else:
            await session.commit()
