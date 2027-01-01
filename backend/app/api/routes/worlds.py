from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel.ext.asyncio.session import AsyncSession

from app.api.deps import get_current_verified_user
from app.db.session import get_session
from app.models import Player, Territory, User
from app.repositories.worlds import get_players_in_active_worlds, get_territories
from app.schemas.world import (
    CastleRead,
    ResourceRead,
    ResourcesRead,
    TerritoryRead,
    WorldMapRead,
    WorldRead,
)
from app.services.buildings import read_castle_state, start_upgrade

router = APIRouter(prefix="/worlds", tags=["worlds"])


@router.get("", response_model=list[WorldRead])
async def list_my_worlds(
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> list[WorldRead]:
    players = await get_players_in_active_worlds(session, current_user.id)
    return [WorldRead(id=player.world_id, nickname=player.nickname) for player in players]


async def _require_player(session: AsyncSession, user: User, world_id: int) -> Player:
    players = await get_players_in_active_worlds(session, user.id)
    player = next((player for player in players if player.world_id == world_id), None)
    if player is None:
        # The same answer for a missing world and someone else's world.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="World not found")
    return player


@router.get("/{world_id}/map", response_model=WorldMapRead)
async def read_world_map(
    world_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> WorldMapRead:
    player = await _require_player(session, current_user, world_id)
    territories = await get_territories(session, world_id)
    return WorldMapRead(
        player_id=player.id,
        territories=[TerritoryRead.model_validate(territory) for territory in territories],
    )


@router.get("/{world_id}/resources", response_model=ResourcesRead)
async def read_resources(
    world_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ResourcesRead:
    player = await _require_player(session, current_user, world_id)
    # Nothing produces resources yet, so every rate is 0.
    return ResourcesRead(
        **{name: ResourceRead(amount=int(getattr(player, name)), per_hour=0) for name in ResourcesRead.model_fields}
    )


async def _require_castle(session: AsyncSession, user: User, world_id: int, territory_id: int) -> Player:
    """The player, if they own this castle."""
    player = await _require_player(session, user, world_id)
    castle = await session.get(Territory, territory_id)
    if castle is None or castle.world_id != world_id or castle.owner_id != player.id or not castle.has_castle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Castle not found")
    return player


@router.get("/{world_id}/castles/{territory_id}", response_model=CastleRead)
async def read_castle(
    world_id: int,
    territory_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> CastleRead:
    await _require_castle(session, current_user, world_id, territory_id)
    return await read_castle_state(session, territory_id)


@router.post("/{world_id}/castles/{territory_id}/buildings/{building_type}/upgrade", response_model=CastleRead)
async def upgrade_building(
    world_id: int,
    territory_id: int,
    building_type: str,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> CastleRead:
    player = await _require_castle(session, current_user, world_id, territory_id)
    await start_upgrade(session, player.id, territory_id, building_type)
    return await read_castle_state(session, territory_id)
