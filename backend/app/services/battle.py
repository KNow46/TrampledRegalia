"""Battles: armies that are enemies and touch start to fight, and fight round by round until the end.

There are always two sides. An army joins against the one it has touched, even if it is an enemy
of some on its own side too; armies of a player who is already there join that player's side.

An army that joins later is a part of the same battle and report. It fights in the phase the
battle is in.

Castles are left out for now: an army standing in a castle neither attacks nor can be attacked.

The log of a battle:
{"armies": [{"army_id", "player_id", "units", "side", "joined_round"}],  # each as it joined
 "rounds": [{"number", "attacks": [...], "losses": [{"player_id", "unit_type", "amount"}]}]}
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timedelta
from itertools import combinations
from math import dist

from sqlmodel import col, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import utcnow
from app.game.battle import ROUND_SECONDS, TOUCH_DISTANCE, Fighter, fight_round
from app.game.hexes import plane_position
from app.game.relations import Relation
from app.game.units import UNITS
from app.models import Army, Battle, BattleParticipant, Player
from app.repositories.battle import (
    get_active_armies,
    get_battle_armies,
    get_due_battles,
    get_hexes,
    get_participant_ids,
)
from app.schemas.events import ArmiesChanged, BattleEnded
from app.services import events
from app.services.march import army_progress, halt_where_it_is
from app.services.production import settle_player
from app.services.relations import get_relations

AreEnemies = Callable[[int, int], bool]


async def _enemies(session: AsyncSession, player_ids: set[int]) -> AreEnemies:
    enemies = {
        (player_id, other)
        for player_id in player_ids
        for other, relation in (await get_relations(session, player_id)).items()
        if relation == Relation.ENEMY
    }
    return lambda first, second: (first, second) in enemies


async def _lock(session: AsyncSession, player_ids: set[int]) -> None:
    """Until the commit nobody else can change the armies of these players."""
    await session.commit()
    await session.exec(update(Player).where(col(Player.id).in_(player_ids)).values(hunger=col(Player.hunger)))


async def _touching_enemies(session: AsyncSession, world_id: int, armies: list[Army]) -> list[tuple[Army, Army]]:
    """The pairs of armies that should fight and do not yet, the closest first."""
    enemies = await _enemies(session, {army.owner_id for army in armies})
    hexes = await get_hexes(session, world_id)
    now = utcnow()
    positions = []
    for army in armies:
        q, r, castle = hexes[army.territory_id]
        if castle and army.next_territory_id is None:
            continue
        end = hexes[army.next_territory_id] if army.next_territory_id is not None else (q, r)
        if any(unit_type in UNITS for unit_type in army.units):
            positions.append((army, plane_position((q, r), end[:2], army_progress(army, now))))
    pairs = [
        (dist(here, there), first, second)
        for (first, here), (second, there) in combinations(positions, 2)
        if (first.battle_id is None or second.battle_id is None) and enemies(first.owner_id, second.owner_id)
    ]
    return [(first, second) for apart, first, second in sorted(pairs, key=lambda p: p[0]) if apart <= TOUCH_DISTANCE]


def army_sides(log: dict) -> dict[int, int]:
    """Army id -> side."""
    # Battles from before there were sides: whoever was first against the rest.
    first = log["armies"][0]["player_id"] if log["armies"] else None
    return {army["army_id"]: army.get("side", int(army["player_id"] != first)) for army in log["armies"]}


def _side_against(battle: Battle, army: Army, enemy: Army) -> int:
    """The side for `army`, which has touched `enemy`."""
    sides = army_sides(battle.log)
    own = (sides[entry["army_id"]] for entry in battle.log["armies"] if entry["player_id"] == army.owner_id)
    return next(own, 1 - sides[enemy.id])


async def _join(session: AsyncSession, battle: Battle, army: Army, side: int, now: datetime) -> None:
    await halt_where_it_is(session, army, now)
    army.battle_id = battle.id
    army.wounds = {}
    session.add(army)
    entry = {
        "army_id": army.id,
        "player_id": army.owner_id,
        "units": dict(army.units),
        "side": side,
        "joined_round": battle.round,
    }
    battle.log = {**battle.log, "armies": [*battle.log["armies"], entry]}
    session.add(battle)
    if await session.get(BattleParticipant, (battle.id, army.owner_id)) is None:
        session.add(BattleParticipant(battle_id=battle.id, player_id=army.owner_id))


async def _join_against(session: AsyncSession, army: Army, enemy: Army, now: datetime) -> None:
    battle = await session.get(Battle, enemy.battle_id)
    await _join(session, battle, army, _side_against(battle, army, enemy), now)


async def _engage(session: AsyncSession) -> None:
    """Start battles, and bring newcomers into those going on."""
    worlds: dict[int, list[Army]] = {}
    for army, world_id in await get_active_armies(session):
        worlds.setdefault(world_id, []).append(army)
    # Looked for without locking first: most of the time there is nothing to do.
    due = [
        (world_id, {army.owner_id for army in armies})
        for world_id, armies in worlds.items()
        if await _touching_enemies(session, world_id, armies)
    ]

    for world_id, owners in due:
        await _lock(session, owners)
        armies = [army for army, world in await get_active_armies(session) if world == world_id]
        now = utcnow()
        for first, second in await _touching_enemies(session, world_id, armies):
            if first.battle_id is None and second.battle_id is None:
                q, r, _ = (await get_hexes(session, world_id))[first.territory_id]
                battle = Battle(
                    world_id=world_id,
                    q=q,
                    r=r,
                    next_round_at=now + timedelta(seconds=ROUND_SECONDS),
                    log={"armies": [], "rounds": []},
                )
                session.add(battle)
                await session.flush()
                await _join(session, battle, first, 0, now)
                await _join(session, battle, second, 1, now)
            elif first.battle_id is None:
                await _join_against(session, first, second, now)
            elif second.battle_id is None:
                await _join_against(session, second, first, now)
            # Else both have joined a battle in the meantime.
        await session.commit()
        events.publish(world_id, ArmiesChanged())


def _release(session: AsyncSession, army: Army) -> None:
    army.battle_id = None
    army.wounds = {}
    session.add(army)


async def _fight(session: AsyncSession, battle_id: int) -> None:
    """One round."""
    owners = {army.owner_id for army in await get_battle_armies(session, battle_id)}
    # What they eat, and so their hunger, up to now; also before units die.
    for player_id in owners:
        await settle_player(session, player_id)
    await _lock(session, owners)
    battle = await session.get(Battle, battle_id, populate_existing=True)
    now = utcnow()
    if battle is None or battle.next_round_at is None or battle.next_round_at > now:
        await session.commit()
        return

    armies = await get_battle_armies(session, battle_id)
    enemies = await _enemies(session, {army.owner_id for army in armies})

    sides = army_sides(battle.log)

    def has_enemy(army: Army) -> bool:
        return any(sides[army.id] != sides[other.id] and enemies(army.owner_id, other.owner_id) for other in armies)

    # No enemies left, e.g. both have taken back their declarations: no round.
    if any(has_enemy(army) for army in armies):
        fighters = [
            Fighter(
                army_id=army.id,
                player_id=army.owner_id,
                side=sides[army.id],
                units=dict(army.units),
                wounds=dict(army.wounds),
                hunger=(await session.get(Player, army.owner_id, populate_existing=True)).hunger,
            )
            for army in armies
        ]
        battle.round += 1
        result = fight_round(fighters, battle.round)

        losses: Counter[tuple[int, str]] = Counter()
        left = []
        for army in armies:
            units = dict(army.units)
            for unit_type, killed in result.losses.get(army.id, {}).items():
                units[unit_type] -= killed
                losses[army.owner_id, unit_type] += killed
            units = {unit_type: amount for unit_type, amount in units.items() if amount > 0}
            if not units:
                await session.delete(army)
                continue
            army.units = units
            army.wounds = result.wounds[army.id]
            session.add(army)
            left.append(army)
        armies = left
        entry = {
            "number": battle.round,
            "attacks": [{**asdict(attack), "damage": round(attack.damage)} for attack in result.attacks],
            "losses": [
                {"player_id": player_id, "unit_type": unit_type, "amount": amount}
                for (player_id, unit_type), amount in losses.items()
            ],
        }
        battle.log = {**battle.log, "rounds": [*battle.log["rounds"], entry]}

    # Whoever has nobody left to fight is free to go.
    fighting = [army for army in armies if has_enemy(army)]
    for army in armies:
        if army not in fighting:
            _release(session, army)
    participants = []
    if fighting:
        battle.next_round_at = now + timedelta(seconds=ROUND_SECONDS)
    else:
        battle.next_round_at = None
        battle.finished_at = now
        participants = await get_participant_ids(session, battle_id)
    session.add(battle)
    world_id = battle.world_id
    await session.commit()

    events.publish(world_id, ArmiesChanged())
    if participants:
        events.publish(world_id, BattleEnded(), player_ids=participants)


async def run_battles(session: AsyncSession) -> None:
    await _engage(session)
    for battle_id in await get_due_battles(session, utcnow()):
        await _fight(session, battle_id)
