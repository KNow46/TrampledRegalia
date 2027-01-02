from datetime import datetime

from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models import Army, Battle, BattleParticipant, Player, Territory, World


async def get_active_armies(session: AsyncSession) -> list[tuple[Army, int]]:
    """All armies in the active worlds, each with its world id."""
    query = (
        select(Army, Player.world_id)
        .join(Player, col(Army.owner_id) == col(Player.id))
        .join(World, col(Player.world_id) == col(World.id))
        .where(col(World.is_active))
        .order_by(col(Army.id))
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())


async def get_hexes(session: AsyncSession, world_id: int) -> dict[int, tuple[int, int, bool]]:
    """Territory id -> (q, r, has castle)."""
    query = select(Territory.id, Territory.q, Territory.r, Territory.has_castle).where(
        col(Territory.world_id) == world_id
    )
    return {territory_id: (q, r, castle) for territory_id, q, r, castle in (await session.exec(query)).all()}


async def get_due_battles(session: AsyncSession, now: datetime) -> list[int]:
    query = select(Battle.id).where(col(Battle.next_round_at) <= now)
    return list((await session.exec(query)).all())


async def get_battle_armies(session: AsyncSession, battle_id: int) -> list[Army]:
    query = (
        select(Army)
        .where(col(Army.battle_id) == battle_id)
        .order_by(col(Army.id))
        .execution_options(populate_existing=True)
    )
    return list((await session.exec(query)).all())


async def get_participant_ids(session: AsyncSession, battle_id: int) -> list[int]:
    query = select(BattleParticipant.player_id).where(col(BattleParticipant.battle_id) == battle_id)
    return list((await session.exec(query)).all())


async def get_reports(session: AsyncSession, player_id: int, limit: int) -> list[tuple[Battle, bool]]:
    """The finished battles of the player, the latest first, each with whether it was seen."""
    query = (
        select(Battle, BattleParticipant.seen)
        .join(BattleParticipant, col(BattleParticipant.battle_id) == col(Battle.id))
        .where(col(BattleParticipant.player_id) == player_id, col(Battle.finished_at).is_not(None))
        .order_by(col(Battle.finished_at).desc(), col(Battle.id).desc())
        .limit(limit)
    )
    return list((await session.exec(query)).all())
