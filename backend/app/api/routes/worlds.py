from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel.ext.asyncio.session import AsyncSession

from app.api.deps import get_current_verified_user
from app.db.session import get_session
from app.models.user import User
from app.repositories.worlds import get_players_in_active_worlds, get_territories
from app.schemas.world import TerritoryRead, WorldMapRead, WorldRead

router = APIRouter(prefix="/worlds", tags=["worlds"])


@router.get("", response_model=list[WorldRead])
async def list_my_worlds(
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> list[WorldRead]:
    players = await get_players_in_active_worlds(session, current_user.id)
    return [WorldRead(id=player.world_id, nickname=player.nickname) for player in players]


@router.get("/{world_id}/map", response_model=WorldMapRead)
async def read_world_map(
    world_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> WorldMapRead:
    players = await get_players_in_active_worlds(session, current_user.id)
    player = next((player for player in players if player.world_id == world_id), None)
    if player is None:
        # The same answer for a missing world and someone else's world.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="World not found")

    territories = await get_territories(session, world_id)
    return WorldMapRead(
        player_id=player.id,
        territories=[TerritoryRead.model_validate(territory) for territory in territories],
    )
